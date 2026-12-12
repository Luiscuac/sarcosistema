"""Cliente local compartido para respuestas JSON estructuradas de Ollama."""
import asyncio
import json
from typing import TypeVar
from urllib.parse import urlsplit

import httpx
from pydantic import BaseModel, ValidationError

TRespuesta = TypeVar('TRespuesta', bound=BaseModel)
_INFERENCIA = asyncio.Semaphore(1)


class ErrorModeloLocal(Exception):
    """Error seguro del proveedor local, sin prompts ni contenido clínico."""


class ClienteOllamaLocal:
    def __init__(self, url='http://127.0.0.1:11434', modelo='qwen2.5:3b',
                 timeout=180, transport=None):
        partes = urlsplit(url)
        if (partes.scheme != 'http' or partes.hostname not in ('127.0.0.1', '::1', 'localhost')
                or partes.username or partes.password or partes.path not in ('', '/')
                or partes.query or partes.fragment):
            raise ValueError('Ollama solo permite HTTP local en loopback.')
        self.url = url.rstrip('/')
        self.modelo = modelo
        self.timeout = timeout
        self.transport = transport

    async def generar_json(self, mensajes: list[dict[str, str]], modelo_respuesta: type[TRespuesta],
                           esquema: dict | None = None):
        try:
            await asyncio.wait_for(_INFERENCIA.acquire(), timeout=0.1)
        except TimeoutError:
            raise ErrorModeloLocal('El modelo local está ocupado. Espera y vuelve a intentarlo.') from None
        try:
            json_schema = esquema or modelo_respuesta.model_json_schema()
            async with asyncio.timeout(self.timeout):
                async with httpx.AsyncClient(timeout=self.timeout, trust_env=False,
                        follow_redirects=False, transport=self.transport) as client:
                    async with client.stream('POST', f'{self.url}/api/chat', json={
                        'model': self.modelo, 'stream': False, 'format': json_schema,
                        'messages': mensajes,
                        'options': {'temperature': 0, 'num_ctx': 8192, 'num_predict': 2400},
                        'keep_alive': '2m',
                    }) as response:
                        response.raise_for_status()
                        data = bytearray()
                        async for chunk in response.aiter_bytes():
                            data.extend(chunk)
                            if len(data) > 128000:
                                raise ValueError('Respuesta excesiva')
            payload = json.loads(data)
            contenido = payload['message']['content']
            if not isinstance(contenido, str):
                raise ValueError('Contenido de respuesta no válido')
            contenido = contenido.strip()
            if contenido.startswith('```json\n') and contenido.endswith('```'):
                contenido = contenido[8:-3].strip()
            return modelo_respuesta.model_validate_json(contenido)
        except (httpx.HTTPError, TimeoutError):
            raise ErrorModeloLocal('El modelo local no está disponible o agotó su tiempo.') from None
        except (ValidationError, ValueError, KeyError, TypeError, json.JSONDecodeError):
            raise ErrorModeloLocal('La salida del modelo local no pudo validarse.') from None
        finally:
            _INFERENCIA.release()
