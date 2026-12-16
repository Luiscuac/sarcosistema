import pytest
from pydantic import ValidationError

from app.consultas.presentation.schemas import DatosRelevantesPaciente


def test_datos_relevantes_rechaza_categorias_excesivas():
    with pytest.raises(ValidationError):
        DatosRelevantesPaciente(
            enfermedades_cronicas=['Diabetes'] * 101,
        )


def test_datos_relevantes_normaliza_duplicados():
    datos = DatosRelevantesPaciente(
        enfermedades_cronicas=['Diabetes', ' diabetes ', 'Hipertensión'],
        organos_faltantes=['Riñón izquierdo'],
    )

    assert datos.enfermedades_cronicas == ['Diabetes', 'Hipertensión']
