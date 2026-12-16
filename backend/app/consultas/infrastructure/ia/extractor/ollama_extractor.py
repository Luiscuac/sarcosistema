"""Adaptador Ollama para extracción revisable de campos de consulta."""
from app.consultas.application.ports.extractor_clinico import ErrorExtractor
from app.consultas.domain.extraccion.modelos import PropuestaClinica
from app.consultas.domain.extraccion import validar_propuesta
from app.consultas.infrastructure.ia.prompt import PROMPT_EXTRACCION
from app.consultas.infrastructure.ia.schemas import CapturaModelo
from app.ia.ollama.infrastructure.client import ClienteOllamaLocal, ErrorModeloLocal


class OllamaExtractorClinico:
    def __init__(self, url='http://127.0.0.1:11434', modelo='qwen2.5:3b',
                 timeout=180, transport=None):
        self.cliente = ClienteOllamaLocal(url, modelo, timeout, transport)
        self.modelo = self.cliente.modelo

    async def extraer(self, transcripcion: str) -> PropuestaClinica:
        try:
            captura = await self.cliente.generar_json([
                {'role': 'system', 'content': PROMPT_EXTRACCION},
                {'role': 'user', 'content': transcripcion},
            ], CapturaModelo)
        except ErrorModeloLocal as exc:
            raise ErrorExtractor(f"{exc}. Puedes continuar manualmente.") from None
        return validar_propuesta(captura.propuestas(), transcripcion)


# Nombre anterior conservado para scripts y pruebas existentes.
OllamaExtractor = OllamaExtractorClinico
