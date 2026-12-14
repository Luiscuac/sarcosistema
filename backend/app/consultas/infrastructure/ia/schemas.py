"""Contrato JSON que Ollama debe respetar (salida estructurada).

El modelo devuelve solo los campos mencionados, cada uno con el valor redactado y
la cita literal que lo respalda. Todos los valores llegan como texto; los signos
vitales se convierten a número al validarlos en el dominio.
"""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.consultas.domain.extraccion import CampoClinico, SalidaModelo, Sugerencia


class RespuestaAnalisisHistorial(BaseModel):
    respuesta: str = Field(min_length=1, max_length=12000)


class SeleccionFuentesHistorial(BaseModel):
    """Claves de documentos autorizados que responden a la conversación actual."""
    model_config = ConfigDict(extra='forbid')
    claves: list[str] = Field(default_factory=list, max_length=40)


class IntencionBusquedaHistorial(BaseModel):
    """Áreas clínicas inferidas para ordenar documentos, no para filtrarlos."""
    model_config = ConfigDict(extra='forbid')
    areas: list[Literal['laboratorio', 'ecografia', 'rayos_x', 'recetas', 'consulta']] = Field(
        default_factory=list, max_length=5
    )
    terminos_busqueda: list[str] = Field(default_factory=list, max_length=12)

    @field_validator('terminos_busqueda')
    @classmethod
    def limpiar_terminos(cls, terminos):
        return [termino.strip()[:80] for termino in terminos if termino.strip()]


class Captura(BaseModel):
    model_config = ConfigDict(extra='forbid')
    campo: CampoClinico
    valor: str = Field(min_length=1, max_length=3000)
    evidencia: str = Field(min_length=1, max_length=3000)
    ambiguo: bool = False


class CapturaModelo(BaseModel):
    model_config = ConfigDict(extra='forbid')
    campos: list[Captura] = Field(default_factory=list, max_length=25)
    multiples_pacientes: bool = False
    identidad_incierta: bool = False

    def propuestas(self) -> SalidaModelo:
        return SalidaModelo(
            campos=[Sugerencia(campo=c.campo, valor=c.valor, evidencia=c.evidencia, ambiguo=c.ambiguo) for c in self.campos],
            multiples_pacientes=self.multiples_pacientes,
            identidad_incierta=self.identidad_incierta,
        )
