from datetime import date, datetime
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from app.accesos.domain.entities import Usuario
from app.accesos.presentation.dependencies.current_user import usuario_actual
from app.imagenes.domain.edad_osea import entrada_estudio
from app.imagenes.presentation import router_edad_osea as eo
from app.main import app

URL = '/imagenes/edad-osea/estudios/10/estimaciones'


@pytest.fixture
def ensayo(monkeypatch):
    detalle = {
        'id': 10, 'estado': 'resultado_en_preparacion',
        'paciente': {'fecha_nacimiento': date(2016, 5, 3), 'sexo': 'F'},
        'adquisicion': {'fecha_hora_adquisicion': datetime(2026, 6, 2, 12)},
        'imagenes': [{'archivo_id': 7, 'proyeccion_codigo': 'PA', 'mime_type': 'image/png', 'hash_sha256': 'a' * 64}],
    }
    repo = AsyncMock()
    repo.detalle.return_value = detalle
    repo.por_clave.return_value = None

    async def guardar(estudio, usuario, clave, entrada, huella, meses, resultado, modelo):
        return {'id': str(uuid4()), 'estudio_id': estudio, 'archivo_id': entrada['archivo_id'],
                'huella_entrada': huella, 'edad_osea_meses': round(resultado), 'edad_cronologica_meses': meses,
                'modelo': modelo, 'creado_en': datetime(2026, 6, 2, 12), 'version_revision': 0, 'revisiones': []}
    repo.guardar.side_effect = guardar
    predecir = AsyncMock(return_value=128.2)
    monkeypatch.setattr(eo.settings, 'radiology_bone_age_enabled', True)
    monkeypatch.setattr(eo, 'predecir', predecir)
    monkeypatch.setitem(app.dependency_overrides, usuario_actual, lambda: Usuario(9, 'ficticio', 'medico', True))
    monkeypatch.setitem(app.dependency_overrides, eo.get_repositorio, lambda: repo)
    return detalle, predecir, repo


async def test_medico_estima_sin_publicar_informe_y_guarda_resultado(client, ensayo):
    _, predecir, repo = ensayo
    r = await client.post(URL, json={'archivo_id': 7, 'confirma_placa': True, 'clave': str(uuid4())})
    assert r.status_code == 200, r.text
    assert r.json()['edad_osea_meses'] == 128
    assert r.json()['edad_cronologica_meses'] == 120
    assert r.json()['version_revision'] == 0
    assert 'huella_entrada' not in r.json()
    predecir.assert_awaited_once()
    assert predecir.call_args.args[1] == 'F'
    repo.guardar.assert_awaited_once()


@pytest.mark.parametrize(('cambio', 'codigo'), [
    ('deshabilitado', 503), ('rayos_x', 403), ('laboratorio', 403), ('no_disponible', 404),
    ('placa_ajena', 404), ('sin_confirmar', 422), ('sin_proyeccion', 422), ('adulto', 422),
    ('derecha', 422), ('dicom', 422), ('sin_fecha', 422), ('sin_sexo', 422),
])
async def test_bloqueos_no_ejecutan_modelo(client, ensayo, monkeypatch, cambio, codigo):
    detalle, predecir, repo = ensayo
    cuerpo = {'archivo_id': 7, 'confirma_placa': True, 'clave': str(uuid4())}
    if cambio == 'deshabilitado':
        monkeypatch.setattr(eo.settings, 'radiology_bone_age_enabled', False)
    elif cambio in ('rayos_x', 'laboratorio'):
        monkeypatch.setitem(app.dependency_overrides, usuario_actual, lambda: Usuario(9, 'ficticio', cambio, True))
    elif cambio == 'no_disponible':
        repo.detalle.return_value = None
    elif cambio == 'placa_ajena':
        cuerpo['archivo_id'] = 19
    elif cambio == 'sin_confirmar':
        cuerpo['confirma_placa'] = False
    elif cambio == 'sin_proyeccion':
        detalle['imagenes'][0]['proyeccion_codigo'] = None
    elif cambio == 'adulto':
        detalle['paciente']['fecha_nacimiento'] = date(1990, 5, 3)
    elif cambio == 'derecha':
        detalle['adquisicion']['lateralidad_realizada'] = 'derecha'
    elif cambio == 'dicom':
        detalle['imagenes'][0]['mime_type'] = 'application/dicom'
    elif cambio == 'sin_fecha':
        detalle['adquisicion']['fecha_hora_adquisicion'] = None
    elif cambio == 'sin_sexo':
        detalle['paciente']['sexo'] = None
    r = await client.post(URL, json=cuerpo)
    assert r.status_code == codigo, r.text
    predecir.assert_not_awaited()
    repo.guardar.assert_not_awaited()


async def test_reintento_no_recalcula_y_no_admite_otra_entrada(client, ensayo):
    detalle, predecir, repo = ensayo
    cuerpo = {'archivo_id': 7, 'confirma_placa': True, 'clave': str(uuid4())}
    entrada, huella, meses = entrada_estudio(detalle, 7)
    repo.por_clave.return_value = await repo.guardar(10, 9, uuid4(), entrada, huella, meses, 128, 'modelo')
    assert (await client.post(URL, json=cuerpo)).status_code == 200
    detalle['paciente']['sexo'] = 'M'
    assert (await client.post(URL, json=cuerpo)).status_code == 409
    predecir.assert_not_awaited()


async def test_error_modelo_no_expone_detalles_ni_guarda(client, ensayo):
    _, predecir, repo = ensayo
    predecir.side_effect = RuntimeError('ruta interna y datos privados')
    r = await client.post(URL, json={'archivo_id': 7, 'confirma_placa': True, 'clave': str(uuid4())})
    assert r.status_code == 503
    assert 'privados' not in r.text
    repo.guardar.assert_not_awaited()


async def test_endpoint_anterior_retirado(client, ensayo):
    r = await client.post('/imagenes/radiologia/estudios/10/edad-osea', json={'archivo_id': 7, 'confirma_placa': True})
    assert r.status_code == 404
