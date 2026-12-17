import pytest
from pydantic import ValidationError

from app.consultas.application.use_cases.analizar_historial import (
    AnalizarHistorial,
    _cita_guia,
    _es_pedido_resumen_general,
    _texto_legible,
    _cantidad_consultas_pedida,
)
from app.consultas.infrastructure.persistence.historial_clinico_repository import _limitar_mensajes
from app.consultas.presentation.schemas import MensajeAnalisis


def test_mensajes_historial_no_superan_limite_pydantic():
    mensajes = [{
        'role': 'assistant',
        'content': 'x' * 15000,
    }]

    limitados = _limitar_mensajes(mensajes)

    assert len(limitados[0]['content']) == 12000


def test_esquema_admite_respuestas_largas_hasta_12000_caracteres():
    mensaje = MensajeAnalisis(role='assistant', content='x' * 12000)
    assert len(mensaje.content) == 12000
    with pytest.raises(ValidationError):
        MensajeAnalisis(role='assistant', content='x' * 12001)


@pytest.mark.parametrize(
    'pregunta',
    [
        'hazme un resumem',
        'hazme un resumen',
        'dame un resumen general del historial',
        'resume el historial completo',
    ],
)
def test_detecta_resumen_general_con_variantes_y_tildes(pregunta):
    assert _es_pedido_resumen_general(pregunta)


@pytest.mark.parametrize(
    'pregunta',
    [
        'hazme un resumen de ecografía',
        'dame un resumen de laboratorio',
        'resume las consultas',
        'resume las recetas',
        'hazme un resumen de Rayos X',
    ],
)
def test_resumen_por_area_no_se_confunde_con_resumen_general(pregunta):
    assert not _es_pedido_resumen_general(pregunta)


@pytest.mark.parametrize(
    'pregunta',
    [
        'solo dime la talla',
        '¿Qué raro encuentras aquí?',
        '¿Qué tan elevada está la glucosa?',
        'Lista las ecografías realizadas',
    ],
)
def test_consultas_especificas_no_se_consideran_resumen_general(pregunta):
    assert not _es_pedido_resumen_general(pregunta)


@pytest.mark.asyncio
async def test_resumen_general_se_divide_por_areas_sin_llamar_al_modelo():
    documentos = [
        {
            'id': 1,
            'tipo': 'dato_relevante',
            'fecha': None,
            'titulo': 'Datos relevantes del paciente',
            'referencia': 'Resumen clínico',
            'contenido': 'Alergias a medicamentos: Penicilina',
        },
        {
            'id': 2,
            'tipo': 'consulta',
            'fecha': '2026-12-10',
            'titulo': 'Consulta médica',
            'referencia': 'Consulta #2',
            'contenido': 'diagnostico_principal: infección respiratoria',
        },
        {
            'id': 3,
            'tipo': 'laboratorio',
            'fecha': '2026-12-11',
            'titulo': 'Laboratorio · Hemograma',
            'referencia': 'LAB-3',
            'contenido': 'Hemoglobina: 13 g/dL',
        },
    ]

    class Repositorio:
        async def obtener_paciente(self, paciente_id):
            return {'id': paciente_id}

        async def listar_documentos_historial(self, paciente_id):
            return documentos

    class AnalizadorNoDebeUsarse:
        async def interpretar_pregunta_historial(self, pregunta, conversacion):
            raise AssertionError('El resumen general no debe depender del modelo')

    resultado = await AnalizarHistorial(
        Repositorio(),
        lambda: AnalizadorNoDebeUsarse(),
    ).ejecutar(1, 'Dame un resumen general del historial', [])

    assert 'Datos relevantes:' in resultado['respuesta']
    assert 'Consultas médicas:' in resultado['respuesta']
    assert 'Laboratorio:' in resultado['respuesta']
    assert 'Ecografías: No hay informes registrados.' in resultado['respuesta']
    assert 'Hemoglobina: 13 g/dL' in resultado['respuesta']
    assert len(resultado['fuentes']) == 3


def test_convierte_json_de_respuesta_a_texto_legible():
    texto = '{"respuesta":"Las consultas muestran mejoría.","evaluacion":"Sin alertas"}'

    resultado = _texto_legible(texto)

    assert resultado == 'Las consultas muestran mejoría.'


@pytest.mark.parametrize(
    'pregunta,cantidad',
    [
        ('resume las últimas dos consultas', 2),
        ('resumen de las últimas 3 consultas', 3),
        ('solo las dos consultas recientes', 2),
    ],
)
def test_detecta_cantidad_de_consultas_recientes(pregunta, cantidad):
    assert _cantidad_consultas_pedida(pregunta) == cantidad


def test_cita_guia_queda_como_extracto_textual():
    texto = ' '.join(['hallazgo clínico'] * 100)

    cita = _cita_guia(texto)

    assert cita.startswith('hallazgo clínico')
    assert cita.endswith('…')
    assert len(cita) <= 601


@pytest.mark.asyncio
async def test_lista_tallas_no_depende_del_redactor():
    documentos = [
        {
            'id': 1,
            'tipo': 'consulta',
            'fecha': '2026-11-10',
            'titulo': 'Consulta médica',
            'contenido': 'talla_cm: 165.0',
        },
        {
            'id': 2,
            'tipo': 'consulta',
            'fecha': '2026-11-30',
            'titulo': 'Consulta médica',
            'contenido': 'talla_cm: 167.0',
        },
    ]

    class Repositorio:
        async def obtener_paciente(self, paciente_id):
            return {'id': paciente_id}

        async def listar_documentos_historial(self, paciente_id):
            return documentos

    class Analizador:
        modelo = 'modelo-ficticio'

        async def interpretar_pregunta_historial(self, pregunta, conversacion):
            return type('Intencion', (), {
                'areas': ['consulta'], 'terminos_busqueda': ['talla']
            })()

        async def seleccionar_fuentes_historial(
            self, candidatos, pregunta, conversacion, pistas_busqueda=''
        ):
            return type('Seleccion', (), {'claves': []})()

        async def analizar_historial(self, contexto, pregunta, conversacion):
            raise AssertionError('El listado factual no debe depender del redactor')

    resultado = await AnalizarHistorial(
        Repositorio(),
        lambda: Analizador(),
    ).ejecutar(1, 'Lista las tallas de las consultas', [])

    assert '165.0 cm' in resultado['respuesta']
    assert '167.0 cm' in resultado['respuesta']


@pytest.mark.asyncio
async def test_lista_signos_vitales_completa_no_depende_del_redactor():
    documentos = [{
        'id': 1,
        'tipo': 'consulta',
        'fecha': '2026-11-30',
        'titulo': 'Consulta médica',
        'contenido': (
            'peso_kg: 80.0\n'
            'talla_cm: 167.0\n'
            'temperatura_c: 37.0\n'
            'frecuencia_cardiaca: 60.0\n'
            'frecuencia_respiratoria: 18.0\n'
            'presion_sistolica: 120.0\n'
            'presion_diastolica: 80.0\n'
            'saturacion_oxigeno: 98.0'
        ),
    }]

    class Repositorio:
        async def obtener_paciente(self, paciente_id):
            return {'id': paciente_id}

        async def listar_documentos_historial(self, paciente_id):
            return documentos

    class Analizador:
        modelo = 'modelo-ficticio'

        async def interpretar_pregunta_historial(self, pregunta, conversacion):
            return type('Intencion', (), {
                'areas': ['consulta'], 'terminos_busqueda': ['signos vitales']
            })()

        async def seleccionar_fuentes_historial(
            self, candidatos, pregunta, conversacion, pistas_busqueda=''
        ):
            return type('Seleccion', (), {'claves': []})()

        async def analizar_historial(self, contexto, pregunta, conversacion):
            raise AssertionError('El listado factual no debe depender del redactor')

    resultado = await AnalizarHistorial(
        Repositorio(),
        lambda: Analizador(),
    ).ejecutar(1, 'Lista todos los signos vitales', [])

    for etiqueta in (
        'Peso', 'Talla', 'Temperatura', 'Frecuencia cardíaca',
        'Frecuencia respiratoria', 'Presión sistólica',
        'Presión diastólica', 'Saturación de oxígeno',
    ):
        assert etiqueta in resultado['respuesta']


@pytest.mark.asyncio
@pytest.mark.parametrize(
    'tipo,pregunta,titulo',
    [
        ('laboratorio', 'Enumera los laboratorios publicados', 'Resultados de laboratorio publicados'),
        ('rayos_x', 'Muestra todos los Rayos X', 'Informes de Rayos X publicados'),
        ('receta_enfermeria', 'Lista las recetas registradas', 'Recetas registradas'),
    ],
)
async def test_listados_areas_clinicas(tipo, pregunta, titulo):
    documentos = [{
        'id': 7,
        'tipo': tipo,
        'fecha': '2026-11-30',
        'titulo': 'Documento de prueba',
        'referencia': 'REF-7',
        'contenido': 'Dato publicado ficticio',
    }]

    area = 'recetas' if tipo.startswith('receta') else (
        'laboratorio' if tipo == 'laboratorio' else 'rayos_x'
    )

    class Repositorio:
        async def obtener_paciente(self, paciente_id):
            return {'id': paciente_id}

        async def listar_documentos_historial(self, paciente_id):
            return documentos

    class Analizador:
        modelo = 'modelo-ficticio'

        async def interpretar_pregunta_historial(self, pregunta, conversacion):
            return type('Intencion', (), {
                'areas': [area], 'terminos_busqueda': []
            })()

        async def seleccionar_fuentes_historial(
            self, candidatos, pregunta, conversacion, pistas_busqueda=''
        ):
            return type('Seleccion', (), {'claves': []})()

        async def analizar_historial(self, contexto, pregunta, conversacion):
            raise AssertionError('El listado factual no debe depender del redactor')

    resultado = await AnalizarHistorial(
        Repositorio(),
        lambda: Analizador(),
    ).ejecutar(1, pregunta, [])

    assert titulo in resultado['respuesta']
    assert 'Dato publicado ficticio' in resultado['respuesta']


@pytest.mark.asyncio
async def test_respuesta_incluye_cita_textual_de_guia_local():
    documentos = [{
        'id': 1,
        'tipo': 'consulta',
        'fecha': '2026-11-30',
        'titulo': 'Consulta médica',
        'contenido': 'diagnostico_principal: anemia',
    }]

    class Repositorio:
        async def obtener_paciente(self, paciente_id):
            return {'id': paciente_id}

        async def listar_documentos_historial(self, paciente_id):
            return documentos

        async def buscar_guias_clinicas(self, pregunta, terminos, contexto):
            return [{
                'documento_id': 'guia-anemia',
                'fragmento_id': 'guia-anemia:1',
                'titulo': 'Guía ficticia de anemia',
                'fuente_url': 'https://example.test/guia.pdf',
                'licencia': 'CC',
                'version': '2026',
                'pagina': 3,
                'sha256': 'a' * 64,
                'texto': 'La hemoglobina confirma la sospecha de anemia en adultos.',
            }]

    class Analizador:
        modelo = 'modelo-ficticio'

        async def interpretar_pregunta_historial(self, pregunta, conversacion):
            return type('Intencion', (), {
                'areas': ['consulta'], 'terminos_busqueda': ['anemia']
            })()

        async def seleccionar_fuentes_historial(
            self, candidatos, pregunta, conversacion, pistas_busqueda=''
        ):
            return type('Seleccion', (), {'claves': ['consulta:1']})()

        async def analizar_historial(self, contexto, pregunta, conversacion):
            assert 'La hemoglobina confirma la sospecha de anemia' in contexto
            return type('Respuesta', (), {'respuesta': 'Se recomienda revisar anemia.'})()

    resultado = await AnalizarHistorial(
        Repositorio(),
        lambda: Analizador(),
    ).ejecutar(1, '¿Qué dice la guía sobre anemia?', [])

    assert resultado['fuentes_guias'][0]['cita'] == (
        'La hemoglobina confirma la sospecha de anemia en adultos.'
    )
