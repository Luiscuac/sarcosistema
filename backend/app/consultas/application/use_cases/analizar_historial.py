from collections.abc import Callable, Sequence
import json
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
    'dato_relevante': {'dato_relevante'},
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


def _cantidad_consultas_pedida(pregunta: str) -> int | None:
    texto = _normalizar_texto(pregunta)
    if 'consulta' not in texto:
        return None
    numeros = {'una': 1, 'dos': 2, 'tres': 3, 'cuatro': 4, 'cinco': 5}
    coincidencia_general = re.search(
        r'\b(?:las\s+)?(una|dos|tres|cuatro|cinco|\d+)'
        r'\s+(?:ultimas\s+)?consultas?\b',
        texto,
    )
    if coincidencia_general:
        numero = coincidencia_general.group(1)
        if numero.isdigit():
            return min(max(int(numero), 1), 20)
        return numeros.get(numero)
    coincidencia = re.search(r'\b(?:ultimas|pasadas|recientes)\s+(?:(\d+)|([a-z]+))\b', texto)
    if coincidencia:
        numero = coincidencia.group(1)
        palabra = coincidencia.group(2)
        if numero:
            return min(max(int(numero), 1), 20)
        return numeros.get(palabra)
    coincidencia = re.search(r'\b(?:primeras|ultimas|pasadas|recientes)\s+([a-z]+)\s+consulta', texto)
    if coincidencia:
        return numeros.get(coincidencia.group(1))
    return None


def _respuesta_ultimas_consultas(documentos: list[dict], cantidad: int) -> str:
    consultas = [documento for documento in documentos if documento['tipo'] == 'consulta']
    consultas = sorted(
        consultas,
        key=lambda documento: str(documento.get('fecha') or ''),
        reverse=True,
    )[:cantidad]
    if not consultas:
        return 'No hay consultas médicas registradas.'
    bloques = [f"## Resumen de las últimas {len(consultas)} consultas"]
    for indice, consulta in enumerate(consultas, 1):
        bloques.append(
            f"\n### Consulta {indice} · {_formatear_fecha(consulta)}"
            f"\n{consulta.get('contenido') or 'Sin detalles registrados.'}"
        )
    return '\n'.join(bloques)


def _es_pedido_resumen_general(pregunta: str) -> bool:
    texto = _normalizar_texto(pregunta)
    areas_especificas = (
        'ecografia',
        'ecografias',
        'ultrason',
        'laboratorio',
        'labo',
        'hemograma',
        'rayos x',
        'radiografia',
        'radiologia',
        'consulta',
        'consultas',
        'receta',
        'recetas',
        'farmacia',
        'dato relevante',
        'datos relevantes',
        'alergia',
        'alergias',
    )
    if any(expresion in texto for expresion in areas_especificas):
        return False
    palabras = set(texto.split())
    contiene_solicitud = any(
        expresion in texto
        for expresion in ('dame', 'hazme', 'haz un', 'resume', 'resumeme', 'describe')
    )
    contiene_resumen = any(
        palabra.startswith(('resum', 'resuem'))
        for palabra in palabras
    )
    if contiene_solicitud and contiene_resumen:
        return True
    expresiones = (
        'resumen general',
        'resumen del historial',
        'resumen completo',
        'resume el historial',
        'resumeme el historial',
        'dame un resumen',
        'dame el resumen',
        'hazme un resumen',
        'haz un resumen',
        'describe el historial',
        'vision general',
        'panorama general',
        'todo el historial',
        'historial completo',
    )
    return any(expresion in texto for expresion in expresiones)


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


def _respuesta_resumen_general(documentos: list[dict]) -> str:
    areas = (
        ('dato_relevante', 'Datos relevantes'),
        ('consulta', 'Consultas médicas'),
        ('laboratorio', 'Laboratorio'),
        ('ecografia', 'Ecografías'),
        ('rayos_x', 'Rayos X'),
        ('rayos_x_externo', 'Informes externos de Rayos X'),
        ('receta_enfermeria', 'Recetas registradas'),
        ('receta_farmacia', 'Recetas de farmacia'),
    )
    bloques = ['Resumen general del historial clínico']
    for tipo, titulo in areas:
        documentos_area = [documento for documento in documentos if documento['tipo'] == tipo]
        if not documentos_area:
            bloques.append(f"\n{titulo}: No hay informes registrados.")
            continue
        bloques.append(f"\n{titulo}:")
        for documento in documentos_area:
            nombre = str(documento.get('titulo') or titulo)
            referencia = documento.get('referencia')
            encabezado = f"- {nombre}"
            if referencia:
                encabezado += f" · {referencia}"
            encabezado += f" · {_formatear_fecha(documento)}"
            contenido = str(documento.get('contenido') or '').strip()
            bloques.append(f"{encabezado}\n  {contenido}" if contenido else encabezado)
    return '\n'.join(bloques)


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


def _texto_legible(texto: str) -> str:
    texto = str(texto or '').strip()
    if texto.startswith('```'):
        texto = re.sub(r'^```(?:json|markdown|text)?\s*', '', texto, flags=re.IGNORECASE)
        texto = re.sub(r'\s*```$', '', texto)
    try:
        valor = json.loads(texto)
    except (json.JSONDecodeError, TypeError):
        return texto
    if isinstance(valor, dict):
        if isinstance(valor.get('respuesta'), str):
            return valor['respuesta']
        bloques = []
        for clave, contenido in valor.items():
            etiqueta = str(clave).replace('_', ' ').strip().capitalize()
            if isinstance(contenido, list):
                detalle = '\n'.join(
                    f"- {item if isinstance(item, str) else json.dumps(item, ensure_ascii=False)}"
                    for item in contenido
                )
            elif isinstance(contenido, dict):
                detalle = '\n'.join(
                    f"- **{str(subclave).replace('_', ' ').capitalize()}:** "
                    f"{json.dumps(subcontenido, ensure_ascii=False) if not isinstance(subcontenido, str) else subcontenido}"
                    for subclave, subcontenido in contenido.items()
                )
            else:
                detalle = str(contenido)
            bloques.append(f"## {etiqueta}\n{detalle}")
        return '\n\n'.join(bloques)
    if isinstance(valor, list):
        return '\n'.join(
            f"- {item if isinstance(item, str) else json.dumps(item, ensure_ascii=False)}"
            for item in valor
        )
    return str(valor)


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
        cantidad_consultas = _cantidad_consultas_pedida(pregunta)
        if cantidad_consultas is not None:
            respuesta = _respuesta_ultimas_consultas(documentos, cantidad_consultas)
            consultas = [documento for documento in documentos if documento['tipo'] == 'consulta']
            fuentes = [{
                'id': documento['id'],
                'clave': f"consulta:{documento['id']}",
                'tipo': 'consulta',
                'titulo': documento['titulo'],
                'referencia': documento.get('referencia'),
                'fecha': documento.get('fecha'),
                'motivo': documento.get('motivo'),
                'extracto': re.sub(r'\s+', ' ', str(documento.get('contenido') or '')).strip()[:600],
            } for documento in sorted(
                consultas, key=lambda documento: str(documento.get('fecha') or ''), reverse=True
            )[:cantidad_consultas]]
            return {
                'respuesta': respuesta,
                'modelo': 'resumen-local',
                'fuentes': fuentes,
                'fuentes_guias': [],
                'fuentes_analizadas': len(fuentes),
                'fuentes_disponibles': len(consultas),
                'fuentes_relevantes': len(fuentes),
                'consultas_analizadas': len(fuentes),
                'consultas_disponibles': len(consultas),
                'consultas_relevantes': len(fuentes),
                'contexto_recortado': False,
                'requiere_revision': True,
            }
        if _es_pedido_resumen_general(pregunta):
            fuentes = [{
                'id': documento['id'],
                'clave': f"{documento['tipo']}:{documento['id']}",
                'tipo': documento['tipo'],
                'titulo': documento['titulo'],
                'referencia': documento.get('referencia'),
                'fecha': documento.get('fecha'),
                'motivo': documento.get('motivo'),
                'solicitud_id': documento.get('solicitud_id'),
                'estudio_id': documento.get('estudio_id'),
                'extracto': re.sub(r'\s+', ' ', str(documento.get('contenido') or '')).strip()[:600],
            } for documento in documentos]
            return {
                'respuesta': _respuesta_resumen_general(documentos),
                'modelo': 'resumen-local',
                'fuentes': fuentes,
                'fuentes_guias': [],
                'fuentes_analizadas': len(fuentes),
                'fuentes_disponibles': len(documentos),
                'fuentes_relevantes': len(documentos),
                'consultas_analizadas': len(fuentes),
                'consultas_disponibles': len(documentos),
                'consultas_relevantes': len(documentos),
                'contexto_recortado': False,
                'requiere_revision': True,
            }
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
            (area for area in ('dato_relevante', 'consulta', 'ecografia', 'laboratorio', 'rayos_x', 'recetas')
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
        claves_contexto = list(claves_validas)
        if not pedido_listado:
            for documento in candidatos.documentos:
                if documento['tipo'] == 'dato_relevante':
                    clave = f"dato_relevante:{documento['id']}"
                    if clave not in claves_contexto:
                        claves_contexto.insert(0, clave)
        contexto = construir_contexto_seleccionado(
            candidatos.documentos, claves_contexto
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
        elif pedido_listado and area_listado == 'dato_relevante':
            respuesta_local = _respuesta_documentos(
                'Datos relevantes del paciente', documentos_listado,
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
            'respuesta': _texto_legible(resultado.respuesta),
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
