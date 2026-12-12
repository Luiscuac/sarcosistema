from collections.abc import Sequence
from typing import Protocol


class ErrorAnalizadorHistorial(Exception):
    """Fallo seguro al seleccionar fuentes o responder sobre el historial."""


class MensajeConversacion(Protocol):
    role: str
    content: str


class RespuestaHistorial(Protocol):
    respuesta: str


class SeleccionHistorial(Protocol):
    claves: list[str]


class AnalizadorHistorial(Protocol):
    modelo: str

    async def seleccionar_fuentes_historial(
        self, candidatos: str, pregunta: str, conversacion: Sequence[MensajeConversacion]
    ) -> SeleccionHistorial: ...

    async def analizar_historial(
        self, contexto: str, pregunta: str, conversacion: Sequence[MensajeConversacion]
    ) -> RespuestaHistorial: ...
