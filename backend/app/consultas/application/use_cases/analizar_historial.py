from collections.abc import Callable, Sequence
import re
import unicodedata

from app.consultas.application.ports.analizador_historial import AnalizadorHistorial, MensajeConversacion
from app.consultas.application.ports.historial_clinico_repository import HistorialClinicoRepository
from app.consultas.application.services.contexto_historial import (
    construir_contexto_seleccionado, preparar_candidatos,
    tipos_prioritarios_pregunta, terminos_busqueda_pregunta,
)


TIPOS_POR_AREA = {
    'consulta': {'consulta'},
    'ecografia': {'ecografia'},
    'laboratorio': {'laboratorio'},
    'rayos_x': {'rayos_x', 'rayos_x_externo'},
    'recetas': {'receta_enfermeria', 'receta_farmacia'},
}

SIGNOS_VITALES = (
    ('peso_kg', 'Peso', 'kg'),
    ('talla_cm', 'Talla', 'cm'),
    ('temperatura_c', 'Temperatura', '°C'),
    ('frecuencia_cardiaca', 'Frecuencia cardíaca', 'lpm'),
    ('frecuencia_respiratoria', 'Frecuencia respiratoria', 'rpm'),
    ('presion_sistolica', 'Presión sistólica', 'mmHg'),
    ('presion_diastolica', 'Presión diastólica', 'mmHg'),
    ('saturacion_oxigeno', 'Saturación de oxígeno', '%'),
)


def _normalizar_texto(texto: str) -> str:
    normalizado = unicodedata.normalize('NFKD', texto.casefold())
    normalizado = ''.join(
        caracter for caracter in normalizado
        if not unicodedata.combining(caracter)
    )
    return re.sub(r'[^a-z0-9]+', ' ', normalizado).strip()


def _es_pedido_listado(pregunta: str) -> bool:
    texto = _normalizar_texto(pregunta)
    return any(expresion in texto for expresion in (
        'lista', 'enumera', 'muestra', 'dime', 'cuales', 'todas', 'todo',
        'realizadas', 'registrados', 'registradas',
    ))


def _campos_signos_solicitados(pregunta: str) -> list[tuple[str, str, str]]:
    texto = _normalizar_texto(pregunta)
    if 'signos vitales' in texto or 'constantes vitales' in texto:
        return list(SIGNOS_VITALES)
    palabras = {
        'peso_kg': ('peso',),
        'talla_cm': ('talla', 'estatura', 'altura'),
        'temperatura_c': ('temperatura',),
        'frecuencia_cardiaca': ('frecuencia cardiaca', 'pulso'),
        'frecuencia_respiratoria': ('frecuencia respiratoria', 'respiracion'),
        'presion_sistolica': ('presion', 'arterial'),
        'presion_diastolica': ('presion', 'arterial'),
        'saturacion_oxigeno': ('saturacion', 'oxigeno'),
    }
    campos = {campo for campo, expresiones in palabras.items()
              if any(expresion in texto for expresion in expresiones)}
    return [campo for campo in SIGNOS_VITALES if campo[0] in campos]


def _formatear_fecha(documento: dict) -> str:
    return str(documento.get('fecha') or 'fecha sin registrar')


def _respuesta_documentos(titulo: str, documentos: list[dict]) -> str:
    if not documentos:
        return f"No se encontraron {titulo.lower()}."
    bloques = []
    for documento in documentos:
        nombre = str(documento.get('titulo') or titulo)
        referencia = documento.get('referencia')
        encabezado = f"- {nombre}"
        if referencia:
            encabezado += f" · {referencia}"
        encabezado += f" · {_formatear_fecha(documento)}"
        contenido = str(documento.get('contenido') or '').strip()
        bloques.append(f"{encabezado}\n  {contenido}" if contenido else encabezado)
    return f"{titulo}:\n" + '\n'.join(bloques)


def _respuesta_signos(documentos: list[dict], campos: list[tuple[str, str, str]]) -> str:
    if not campos:
        return ''
    filas = []
    for documento in documentos:
        contenido = str(documento.get('contenido') or '')
        valores = []
        for campo, etiqueta, unidad in campos:
            coincidencia = re.search(
                rf'{re.escape(campo)}:\s*(-?\d+(?:[.,]\d+)?)',
                contenido,
                flags=re.IGNORECASE,
            )
            if coincidencia:
                valores.append(
                    f"{etiqueta}: {coincidencia.group(1).replace(',', '.')} {unidad}"
                )
        if valores:
            filas.append(f"- {_formatear_fecha(documento)} · " + ' · '.join(valores))
    if not filas:
        nombres = ', '.join(etiqueta for _, etiqueta, _ in campos)
        return f"No se encontraron {nombres.lower()} registrados en las consultas."
    return 'Signos vitales registrados:\n' + '\n'.join(filas)


def _cita_guia(texto: str, limite: int = 600) -> str:
    cita = re.sub(r'\s+', ' ', str(texto or '')).strip()
    if len(cita) <= limite:
        return cita
    return f"{cita[:limite].rstrip()}…"


class AnalizarHistorial:
    def __init__(self, repositorio: HistorialClinicoRepository,
                 obtener_analizador: Callable[[], AnalizadorHistorial]):
        self.repositorio = repositorio
        self.obtener_analizador = obtener_analizador

    async def ejecutar(
        self, paciente_id: int, pregunta: str, conversacion: Sequence[MensajeConversacion]
    ) -> dict[str, object]:
        if await self.repositorio.obtener_paciente(paciente_id) is None:
            raise LookupError('Paciente no encontrado.')

        documentos = await self.repositorio.listar_documentos_historial(paciente_id)
        analizador = self.obtener_analizador()
        intencion = await analizador.interpretar_pregunta_historial(pregunta, conversacion)
        areas = intencion.areas or tipos_prioritarios_pregunta(pregunta)
        terminos = intencion.terminos_busqueda or terminos_busqueda_pregunta(pregunta)
        candidatos = preparar_candidatos(
            documentos, pregunta, areas_prioritarias=areas,
            terminos_busqueda=terminos,
        )
        seleccion_ia = await analizador.seleccionar_fuentes_historial(
            candidatos.texto, pregunta, conversacion,
            pistas_busqueda=(
                f"Áreas: {', '.join(areas)}. "
                f"Términos: {', '.join(terminos)}."
            ),
        )
        claves_candidatas = {
            f"{documento['tipo']}:{documento['id']}"
            for documento in candidatos.documentos
        }
        claves_validas = [
            clave for clave in seleccion_ia.claves
            if clave in claves_candidatas
        ]
        pedido_listado = _es_pedido_listado(pregunta)
        area_listado = next(
            (area for area in ('consulta', 'ecografia', 'laboratorio', 'rayos_x', 'recetas')
             if area in areas),
            None,
        )
        if pedido_listado and area_listado:
            claves_validas = [
                f"{documento['tipo']}:{documento['id']}"
                for documento in candidatos.documentos
                if documento['tipo'] in TIPOS_POR_AREA[area_listado]
            ]
        elif not claves_validas and areas:
            tipos_fallback = set(areas)
            claves_validas = [
                f"{documento['tipo']}:{documento['id']}"
                for documento in candidatos.documentos
                if documento['tipo'] in tipos_fallback
            ]
        contexto = construir_contexto_seleccionado(
            candidatos.documentos, claves_validas
        )
        respuesta_local = None
        documentos_seleccionados = {
            f"{documento['tipo']}:{documento['id']}": documento
            for documento in candidatos.documentos
        }
        documentos_listado = [
            documentos_seleccionados[clave]
            for clave in claves_validas
            if clave in documentos_seleccionados
        ]
        if pedido_listado and area_listado == 'consulta':
            campos = _campos_signos_solicitados(pregunta)
            respuesta_local = (
                _respuesta_signos(documentos_listado, campos)
                if campos else None
            )
        elif pedido_listado and area_listado == 'ecografia':
            respuesta_local = _respuesta_documentos(
                'Ecografías realizadas', documentos_listado,
            )
        elif pedido_listado and area_listado == 'laboratorio':
            respuesta_local = _respuesta_documentos(
                'Resultados de laboratorio publicados', documentos_listado,
            )
        elif pedido_listado and area_listado == 'rayos_x':
            respuesta_local = _respuesta_documentos(
                'Informes de Rayos X publicados', documentos_listado,
            )
        elif pedido_listado and area_listado == 'recetas':
            respuesta_local = _respuesta_documentos(
                'Recetas registradas', documentos_listado,
            )
        buscar_guias = getattr(self.repositorio, 'buscar_guias_clinicas', None)
        fragmentos_guias = []
        if respuesta_local is None:
            fragmentos_guias = (
                await buscar_guias(pregunta, terminos, contexto.texto)
                if buscar_guias else []
            )
        contexto_respuesta = contexto.texto
        if fragmentos_guias:
            secciones_guias = '\n\n'.join(
                f"Guía: {guia['titulo']} | Versión: {guia['version']} | "
                f"Página: {guia['pagina']} | Fuente: {guia['fuente_url']}\n{guia['texto']}"
                for guia in fragmentos_guias
            )
            contexto_respuesta += (
                '\n\nREFERENCIAS GENERALES DE GUÍAS (no son datos del paciente):\n'
                + secciones_guias
            )
        if respuesta_local is not None:
            resultado = type(
                'RespuestaLocal',
                (),
                {'respuesta': respuesta_local},
            )()
        else:
            resultado = await analizador.analizar_historial(
                contexto_respuesta, pregunta, conversacion
            )
        return {
            'respuesta': resultado.respuesta,
            'modelo': analizador.modelo,
            'fuentes': contexto.fuentes,
            'fuentes_guias': [{
                'id': guia['documento_id'], 'fragmento_id': guia['fragmento_id'],
                'titulo': guia['titulo'], 'fuente_url': guia['fuente_url'],
                'licencia': guia['licencia'], 'version': guia['version'],
                'pagina': guia['pagina'], 'sha256': guia['sha256'],
                'cita': _cita_guia(guia['texto']),
            } for guia in fragmentos_guias],
            'fuentes_analizadas': len(contexto.fuentes),
            'fuentes_disponibles': len(documentos),
            'fuentes_relevantes': len(candidatos.documentos),
            # Alias conservados para clientes anteriores.
            'consultas_analizadas': len(contexto.fuentes),
            'consultas_disponibles': len(documentos),
            'consultas_relevantes': len(candidatos.documentos),
            'contexto_recortado': candidatos.recortado or contexto.recortado,
            'requiere_revision': True,
        }
