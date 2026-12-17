import pytest

from app.consultas.application.services.contexto_historial import preparar_candidatos
from app.consultas.application.use_cases.analizar_historial import AnalizarHistorial
from app.consultas.infrastructure.ia.prompt import crear_prompt_historial


@pytest.mark.asyncio
async def test_datos_relevantes_se_incluyen_en_el_analisis():
    documentos = [{
        'id': 8,
        'tipo': 'dato_relevante',
        'fecha': None,
        'titulo': 'Datos relevantes del paciente',
        'referencia': 'Resumen clínico',
        'contenido': (
            'Enfermedades crónicas: Diabetes, Hipertensión\n'
            'Alergias a medicamentos: Penicilina'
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
                'areas': ['dato_relevante'], 'terminos_busqueda': ['alergia']
            })()

        async def seleccionar_fuentes_historial(
            self, candidatos, pregunta, conversacion, pistas_busqueda=''
        ):
            assert 'dato_relevante:8' in candidatos
            return type('Seleccion', (), {'claves': ['dato_relevante:8']})()

        async def analizar_historial(self, contexto, pregunta, conversacion):
            assert 'Penicilina' in contexto
            return type('Respuesta', (), {
                'respuesta': 'El resumen registra alergia a penicilina.'
            })()

    resultado = await AnalizarHistorial(
        Repositorio(), lambda: Analizador()
    ).ejecutar(8, '¿Tiene alergias medicamentosas?', [])

    assert resultado['fuentes'][0]['tipo'] == 'dato_relevante'
    assert resultado['fuentes'][0]['extracto'].startswith('Enfermedades crónicas')


@pytest.mark.asyncio
async def test_datos_relevantes_se_agregan_a_cualquier_analisis_no_listado():
    documentos = [{
        'id': 8,
        'tipo': 'dato_relevante',
        'fecha': None,
        'titulo': 'Datos relevantes del paciente',
        'referencia': 'Resumen clínico',
        'contenido': 'Alergias a medicamentos: Alergia a las nueces',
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
                'areas': [], 'terminos_busqueda': []
            })()

        async def seleccionar_fuentes_historial(
            self, candidatos, pregunta, conversacion, pistas_busqueda=''
        ):
            return type('Seleccion', (), {'claves': []})()

        async def analizar_historial(self, contexto, pregunta, conversacion):
            assert 'Alergia a las nueces' in contexto
            return type('Respuesta', (), {'respuesta': 'Se registran alergias relevantes.'})()

    resultado = await AnalizarHistorial(
        Repositorio(), lambda: Analizador()
    ).ejecutar(8, '¿Cómo debe considerarse el paciente?', [])

    assert resultado['fuentes'][0]['tipo'] == 'dato_relevante'


@pytest.mark.asyncio
async def test_intencion_ia_prioriza_laboratorio_aunque_pregunta_tenga_abreviacion():
    documentos = [
        {'id': 1, 'tipo': 'consulta', 'fecha': '2026-12-14', 'titulo': 'Consulta', 'contenido': 'x' * 80},
        {'id': 2, 'tipo': 'laboratorio', 'fecha': '2026-12-13', 'titulo': 'Laboratorio', 'contenido': 'glucosa 95'},
    ]

    class Repositorio:
        async def obtener_paciente(self, paciente_id):
            return {'id': paciente_id}

        async def listar_documentos_historial(self, paciente_id):
            return documentos

    class Analizador:
        modelo = 'modelo-ficticio'
        pregunta_seleccionada = None

        async def interpretar_pregunta_historial(self, pregunta, conversacion):
            assert pregunta == 'como salio el labo?'
            return type('Intencion', (), {
                'areas': ['laboratorio'], 'terminos_busqueda': ['glucosa']
            })()

        async def seleccionar_fuentes_historial(
            self, candidatos, pregunta, conversacion, pistas_busqueda=''
        ):
            self.pregunta_seleccionada = pregunta
            assert 'laboratorio:2' in candidatos
            assert 'glucosa' in pistas_busqueda
            return type('Seleccion', (), {'claves': ['laboratorio:2']})()

        async def analizar_historial(self, contexto, pregunta, conversacion):
            assert 'glucosa 95' in contexto
            return type('Respuesta', (), {'respuesta': 'El informe registra glucosa 95.'})()

    analizador = Analizador()
    resultado = await AnalizarHistorial(Repositorio(), lambda: analizador).ejecutar(
        8, 'como salio el labo?', []
    )

    assert resultado['fuentes'][0]['tipo'] == 'laboratorio'
    assert resultado['fuentes'][0]['extracto'] == 'glucosa 95'
    assert analizador.pregunta_seleccionada == 'como salio el labo?'


def test_categoria_inferida_prioriza_documento_dentro_del_limite():
    documentos = [
        {'id': 1, 'tipo': 'consulta', 'fecha': '2026-12-14', 'titulo': 'Consulta', 'contenido': 'x' * 80},
        {'id': 2, 'tipo': 'laboratorio', 'fecha': '2026-12-13', 'titulo': 'Laboratorio', 'contenido': 'glucosa 95'},
    ]

    candidatos = preparar_candidatos(
        documentos, 'pregunta con error', limite_caracteres=180, areas_prioritarias=['laboratorio']
    )

    assert [documento['tipo'] for documento in candidatos.documentos] == ['laboratorio']


def test_termino_interpretado_prioriza_informe_con_parametro_aunque_sea_mas_antiguo():
    documentos = [
        {'id': 1, 'tipo': 'laboratorio', 'fecha': '2026-12-14', 'titulo': 'Perfil general', 'contenido': 'hemoglobina 12'},
        {'id': 2, 'tipo': 'laboratorio', 'fecha': '2026-12-10', 'titulo': 'Hemograma', 'contenido': 'hemoglobina glicosilada 7.1'},
    ]

    candidatos = preparar_candidatos(
        documentos, 'pregunta con error', areas_prioritarias=['laboratorio'],
        terminos_busqueda=['hemoglobina glicosilada'],
    )

    assert candidatos.documentos[0]['id'] == 2


def test_prompt_de_respuesta_prioriza_resultados_presentes_y_contexto_actual():
    prompt = crear_prompt_historial('laboratorio: glucosa 95 mg/dL')

    assert 'respuestas anteriores del asistente' in prompt
    assert 'No afirmes que no hay resultados' in prompt
    assert 'glucosa 95 mg/dL' in prompt


@pytest.mark.asyncio
async def test_seleccion_con_claves_inventadas_hace_fallback_a_consultas():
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
                'areas': [], 'terminos_busqueda': []
            })()

        async def seleccionar_fuentes_historial(
            self, candidatos, pregunta, conversacion, pistas_busqueda=''
        ):
            return type('Seleccion', (), {
                'claves': ['talla_cm: 167.0', 'talla_cm: 165.0']
            })()

        async def analizar_historial(self, contexto, pregunta, conversacion):
            assert 'talla_cm: 165.0' in contexto
            assert 'talla_cm: 167.0' in contexto
            return type('Respuesta', (), {'respuesta': 'Tallas: 165 y 167 cm.'})()

    resultado = await AnalizarHistorial(Repositorio(), lambda: Analizador()).ejecutar(
        1, 'Lista las tallas de las consultas', []
    )

    assert resultado['fuentes_analizadas'] == 2
