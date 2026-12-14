"""Adaptador Ollama para selección de fuentes y chat del historial clínico."""
from collections.abc import Sequence
from typing import TypeVar

from pydantic import BaseModel

from app.consultas.application.ports.analizador_historial import (
    ErrorAnalizadorHistorial,
    MensajeConversacion,
)
from app.consultas.infrastructure.ia.prompt import (
    crear_prompt_historial, crear_prompt_intencion_historial, crear_prompt_seleccion_historial,
)
from app.consultas.infrastructure.ia.schemas import (
    IntencionBusquedaHistorial, RespuestaAnalisisHistorial, SeleccionFuentesHistorial,
)
from app.ia.ollama.infrastructure.client import ClienteOllamaLocal, ErrorModeloLocal

TModelo = TypeVar('TModelo', bound=BaseModel)


class OllamaAnalizadorHistorial:
    def __init__(self, url='http://127.0.0.1:11434', modelo='qwen2.5:3b',
                 timeout=180, transport=None):
        self.cliente = ClienteOllamaLocal(url, modelo, timeout, transport)
        self.modelo = self.cliente.modelo

    async def seleccionar_fuentes_historial(
        self,
        candidatos: str,
        pregunta: str,
        conversacion: Sequence[MensajeConversacion],
        pistas_busqueda: str = '',
    ) -> SeleccionFuentesHistorial:
        mensajes = [{'role': 'system', 'content': crear_prompt_seleccion_historial(candidatos, pistas_busqueda)}]
        mensajes.extend({'role': item.role, 'content': item.content} for item in conversacion)
        mensajes.append({'role': 'user', 'content': pregunta})
        return await self._generar(mensajes, SeleccionFuentesHistorial)

    async def interpretar_pregunta_historial(
        self, pregunta: str, conversacion: Sequence[MensajeConversacion]
    ) -> IntencionBusquedaHistorial:
        mensajes = [{'role': 'system', 'content': crear_prompt_intencion_historial()}]
        mensajes.extend({'role': item.role, 'content': item.content} for item in conversacion)
        mensajes.append({'role': 'user', 'content': pregunta})
        return await self._generar(mensajes, IntencionBusquedaHistorial)

    async def analizar_historial(
        self,
        contexto: str,
        pregunta: str,
        conversacion: Sequence[MensajeConversacion],
    ) -> RespuestaAnalisisHistorial:
        mensajes = [{'role': 'system', 'content': crear_prompt_historial(contexto)}]
        mensajes.extend({'role': item.role, 'content': item.content} for item in conversacion)
        mensajes.append({'role': 'user', 'content': pregunta})
        return await self._generar(mensajes, RespuestaAnalisisHistorial)

    async def _generar(
        self,
        mensajes: list[dict[str, str]],
        esquema: type[TModelo],
    ) -> TModelo:
        try:
            return await self.cliente.generar_json(mensajes, esquema)
        except ErrorModeloLocal as exc:
            raise ErrorAnalizadorHistorial(str(exc)) from None
