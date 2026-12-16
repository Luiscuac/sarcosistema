from dataclasses import replace

from app.accesos.presentation.dependencies.current_user import usuario_actual
from app.config.database import get_db
from app.consultas.domain.alergias import alergias_en_receta
from app.consultas.presentation.schemas import AlergiasMedicamentos
from app.main import app


def test_coincidencia_normalizada_en_medicamento_combinado():
    nombres = AlergiasMedicamentos(medicamentos=[' Amoxicilina ', 'amoxicilina']).medicamentos
    assert alergias_en_receta(nombres, ['Paracetamol', ' AMÓXICILINA + ácido clavulánico ']) == ['amoxicilina']
    assert alergias_en_receta(nombres, ['AmoxicilinaX']) == []
    assert alergias_en_receta(None, ['Amoxicilina']) == []


async def test_emision_bloquea_coincidencia_antes_de_insertar(client, usuarios, monkeypatch):
    class Resultado:
        def mappings(self):
            return self

        def one_or_none(self):
            return {'alergias_medicamentos': ['Amoxicilina']}

    class BaseFalsa:
        llamadas = []

        async def execute(self, consulta, parametros):
            self.llamadas.append((str(consulta), parametros))
            return Resultado()

    db = BaseFalsa()
    monkeypatch.setitem(app.dependency_overrides, usuario_actual, lambda: replace(usuarios, rol='medico'))
    monkeypatch.setitem(app.dependency_overrides, get_db, lambda: db)
    respuesta = await client.post('/enfermeria/pacientes/10/recetas-medicas', json={
        'medicamentos': [{'nombre_generico': 'AMÓXICILINA', 'forma_concentracion': 'de prueba',
                          'indicaciones': 'ficticias'}],
    })
    assert respuesta.status_code == 409
    assert respuesta.json()['detail']['medicamentos'] == ['Amoxicilina']
    assert len(db.llamadas) == 1
    assert 'SELECT alergias_medicamentos' in db.llamadas[0][0]
