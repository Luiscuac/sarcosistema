"""Reglas de consistencia del cat?logo radiol?gico."""
from .modelos import CATEGORIAS, TIPOS_CAMPO
from .proyecciones import PROYECCIONES
from .plantillas import CLAVES_GENERALES, PLANTILLAS
from .estudios import ESTUDIOS

def validar_catalogo() -> list[str]:
    """Comprueba consistencia interna; devuelve la lista de errores (vacia si es valido)."""
    errores: list[str] = []
    codigos: set[str] = set()
    for estudio in ESTUDIOS:
        if estudio.codigo in codigos:
            errores.append(f'Código duplicado: {estudio.codigo}')
        codigos.add(estudio.codigo)
        if estudio.categoria not in CATEGORIAS:
            errores.append(f'{estudio.codigo}: categoría desconocida {estudio.categoria}')
        if estudio.plantilla not in PLANTILLAS:
            errores.append(f'{estudio.codigo}: plantilla desconocida {estudio.plantilla}')
        for proyeccion in estudio.proyecciones:
            if proyeccion not in PROYECCIONES:
                errores.append(f'{estudio.codigo}: proyección desconocida {proyeccion}')
        if not estudio.protocolos:
            errores.append(f'{estudio.codigo}: sin protocolos')
        for protocolo in estudio.protocolos:
            fuera = set(protocolo.proyecciones) - set(estudio.proyecciones)
            if fuera:
                errores.append(f'{estudio.codigo}/{protocolo.codigo}: proyecciones no permitidas {sorted(fuera)}')
    for plantilla in PLANTILLAS.values():
        claves = [c.clave for c in plantilla.campos]
        if len(claves) != len(set(claves)):
            errores.append(f'Plantilla {plantilla.codigo}: claves repetidas')
        if set(claves) & set(CLAVES_GENERALES):
            errores.append(f'Plantilla {plantilla.codigo}: usa claves reservadas de campos generales')
        for campo in plantilla.campos:
            if campo.tipo not in TIPOS_CAMPO:
                errores.append(f'Plantilla {plantilla.codigo}/{campo.clave}: tipo {campo.tipo} no válido')
            if campo.tipo == 'opcion' and not campo.opciones:
                errores.append(f'Plantilla {plantilla.codigo}/{campo.clave}: opción sin valores')
    return errores
