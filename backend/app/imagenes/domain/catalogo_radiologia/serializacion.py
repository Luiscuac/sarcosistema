"""Representaciones serializables del cat?logo para API y persistencia."""
from .modelos import Campo, EstudioRadiologico, VERSION_CATALOGO
from .proyecciones import PROYECCIONES
from .plantillas import CAMPOS_GENERALES, PLANTILLAS

def _campo_dict(campo: Campo) -> dict:
    datos = {'clave': campo.clave, 'titulo': campo.titulo, 'tipo': campo.tipo, 'ayuda': campo.ayuda}
    if campo.frases:
        datos['frases'] = list(campo.frases)
    if campo.opciones:
        datos['opciones'] = list(campo.opciones)
    if campo.tipo == 'medicion':
        datos.update({'unidad': campo.unidad, 'minimo': campo.minimo, 'maximo': campo.maximo})
    return datos

def plantilla_como_dict(codigo: str) -> dict:
    plantilla = PLANTILLAS[codigo]
    return {
        'codigo': plantilla.codigo,
        'nombre': plantilla.nombre,
        'version': VERSION_CATALOGO,
        'generales': [_campo_dict(c) for c in CAMPOS_GENERALES],
        'apartados': [_campo_dict(c) for c in plantilla.campos],
    }

def configuracion_estudio(estudio: EstudioRadiologico) -> dict:
    """Configuracion serializable (JSON) del estudio, para guardar en BD y enviar al frontend."""
    return {
        'version': VERSION_CATALOGO,
        'categoria': estudio.categoria,
        'region': estudio.region,
        'descripcion': estudio.descripcion,
        'requiere_lateralidad': estudio.requiere_lateralidad,
        'permite_bilateral': estudio.permite_bilateral,
        'detalle_requerido': estudio.detalle_requerido,
        'proyecciones': [{'codigo': c, 'nombre': PROYECCIONES[c].nombre} for c in estudio.proyecciones],
        'protocolos': [{'codigo': p.codigo, 'nombre': p.nombre, 'proyecciones': list(p.proyecciones)} for p in estudio.protocolos],
        'plantilla': plantilla_como_dict(estudio.plantilla),
        'fuente': estudio.fuente,
        'notas': list(estudio.notas),
    }
