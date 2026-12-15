from app.consultas.infrastructure.persistence.repositorio_guias import _crear_consulta


def test_consulta_guias_expande_terminos_clinicos_espanoles_a_ingles():
    pregunta = (
        '¿Qué indica la guía de hipertensión sobre seguimiento y control de la presión arterial '
        'en adultos que inician tratamiento farmacológico?'
    )

    consulta = _crear_consulta(pregunta, ['seguimiento', 'presión arterial'])

    assert 'follow:*' in consulta
    assert 'monitoring:*' in consulta
    assert 'blood:*' in consulta
    assert 'pressure:*' in consulta
    assert 'pharmacological:*' in consulta
    assert 'adults:*' in consulta


def test_consulta_guia_prioriza_sinonimos_antes_de_una_pregunta_larga():
    pregunta = f"{'palabra ' * 60} seguimiento y presión arterial"

    consulta = _crear_consulta(pregunta, ['seguimiento', 'presión arterial'])

    assert 'follow:*' in consulta
    assert 'blood:*' in consulta
    assert 'pressure:*' in consulta
