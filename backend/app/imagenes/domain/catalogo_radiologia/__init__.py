"""API compatible del cat?logo de radiolog?a convencional.

Los tipos, datos, validaci?n y serializaci?n viven en m?dulos por familia.
"""
from .modelos import (
    VERSION_CATALOGO, LATERALIDADES, TIPOS_CAMPO, Proyeccion, Protocolo,
    Campo, Plantilla, EstudioRadiologico, CATEGORIAS,
)
from .proyecciones import PROYECCIONES
from .plantillas import CAMPOS_GENERALES, CLAVES_GENERALES, PLANTILLAS
from .estudios import ESTUDIOS, ESTUDIOS_POR_CODIGO
from .validacion import validar_catalogo
from .serializacion import _campo_dict, configuracion_estudio, plantilla_como_dict
