"""Tipos y constantes comunes del cat?logo radiol?gico."""
from dataclasses import dataclass, field

VERSION_CATALOGO = 1

LATERALIDADES = ('derecha', 'izquierda', 'bilateral')

TIPOS_CAMPO = ('texto', 'opcion', 'medicion')

@dataclass(frozen=True, slots=True)
class Proyeccion:
    codigo: str
    nombre: str

@dataclass(frozen=True, slots=True)
class Protocolo:
    codigo: str
    nombre: str
    proyecciones: tuple[str, ...]

@dataclass(frozen=True, slots=True)
class Campo:
    """Apartado de evaluacion de la plantilla."""

    clave: str
    titulo: str
    tipo: str = 'texto'
    ayuda: str = ''
    frases: tuple[str, ...] = ()
    opciones: tuple[str, ...] = ()
    unidad: str = ''
    minimo: float | None = None
    maximo: float | None = None

@dataclass(frozen=True, slots=True)
class Plantilla:
    codigo: str
    nombre: str
    campos: tuple[Campo, ...]

@dataclass(frozen=True, slots=True)
class EstudioRadiologico:
    codigo: str
    nombre: str
    categoria: str
    region: str
    descripcion: str
    plantilla: str
    proyecciones: tuple[str, ...]
    protocolos: tuple[Protocolo, ...]
    requiere_lateralidad: bool = False
    permite_bilateral: bool = True
    detalle_requerido: str = ''
    fuente: str = ''
    notas: tuple[str, ...] = field(default_factory=tuple)

CATEGORIAS = {
    'torax': 'Tórax',
    'abdomen': 'Abdomen',
    'columna': 'Columna vertebral',
    'pelvis_cadera': 'Pelvis y cadera',
    'extremidad_superior': 'Extremidades superiores',
    'extremidad_inferior': 'Extremidades inferiores',
    'craneo_cara': 'Cráneo y estructuras faciales',
    'cuello': 'Cuello y partes blandas',
}
