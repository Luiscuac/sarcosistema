"""Modelos del dominio para propuestas cl?nicas extra?das."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictFloat, StrictInt, StrictStr

CampoClinico = Literal[
    'motivo_consulta', 'sintomas', 'enfermedad_actual', 'antecedentes',
    'examen_fisico', 'hallazgos', 'observaciones', 'evaluacion_clinica',
    'diagnostico_principal', 'diagnosticos_secundarios', 'tratamiento',
    'medicamentos', 'indicaciones', 'estudios_solicitados', 'referencias',
    'recomendaciones', 'plan_seguimiento', 'peso_kg', 'talla_cm',
    'temperatura_c', 'frecuencia_cardiaca', 'frecuencia_respiratoria',
    'presion_sistolica', 'presion_diastolica', 'saturacion_oxigeno', 'dolor_escala',
]


class Sugerencia(BaseModel):
    """Un dato propuesto para un campo, con la cita del dictado que lo respalda."""
    model_config = ConfigDict(extra='forbid')
    campo: CampoClinico
    valor: StrictStr | StrictFloat | StrictInt
    evidencia: str = Field(min_length=1, max_length=3000)
    ambiguo: bool = False
    alertas: list[str] = Field(default_factory=list)


class SalidaModelo(BaseModel):
    model_config = ConfigDict(extra='forbid')
    campos: list[Sugerencia] = Field(default_factory=list, max_length=25)
    multiples_pacientes: bool = False
    identidad_incierta: bool = False


class PropuestaClinica(BaseModel):
    campos: list[Sugerencia] = Field(default_factory=list)
    advertencias: list[str] = Field(default_factory=list)
    bloqueada: bool = False
