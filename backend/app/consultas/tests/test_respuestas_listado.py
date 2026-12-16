import pytest

from app.consultas.application.use_cases.analizar_historial import (
    AnalizarHistorial,
    _cita_guia,
)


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
