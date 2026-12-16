"""Permisos, adquisición, persistencia e integridad reales; modelo sustituido."""
from unittest.mock import Mock
from uuid import uuid4

import pytest
from sqlalchemy import text

from app.config.settings import settings
from app.imagenes.infrastructure import edad_osea
from app.imagenes.tests.test_radiologia_flujo_postgres import rx, adquirir, solicitar

BASE = '/imagenes/edad-osea/estudios'


@pytest.fixture
async def estudio(rx, monkeypatch):
    monkeypatch.setattr(settings, 'radiology_bone_age_enabled', True)
    modelo = Mock(return_value=122.2)
    monkeypatch.setattr(edad_osea, 'estimar_meses', modelo)
    await rx['db'].execute(text("UPDATE paciente SET fecha_nacimiento='2016-11-16',sexo='F' WHERE id=:p"), {'p': rx['paciente']})
    respuesta = await solicitar(rx, [{'tipo_estudio_id': rx['tipos']['RX_EDAD_OSEA']['id'], 'proyecciones': ['PA']}], rol='medico')
    assert respuesta.status_code == 201, respuesta.text
    eid = respuesta.json()['estudios'][0]['estudio_id']
    assert (await rx['c'].get(f'{BASE}/{eid}', headers=rx['h']['medico'])).status_code == 404
    detalle = await adquirir(rx, eid, ['PA'], imagenes=(10,))
    return rx | {'e': eid, 'archivo': detalle['imagenes'][0]['archivo_id'], 'modelo': modelo}


async def estimar(s):
    cuerpo = {'archivo_id': s['archivo'], 'confirma_placa': True, 'clave': str(uuid4())}
    r = await s['c'].post(f"{BASE}/{s['e']}/estimaciones", json=cuerpo, headers=s['h']['medico'])
    assert r.status_code == 200, r.text
    return r.json(), cuerpo


async def test_flujo_medico_con_acceso_separado_y_revision_historica(estudio):
    s = estudio
    c, h, e = s['c'], s['h'], s['e']
    ruta = f'{BASE}/{e}'
    listado = await c.get(BASE, headers=h['medico'], params={'paciente_id': s['paciente']})
    assert e in [f['id'] for f in listado.json()['estudios']]
    await s['db'].execute(text("UPDATE informe_imagen SET descripcion_texto='BORRADOR PRIVADO' WHERE estudio_id=:e"), {'e': e})
    detalle = (await c.get(ruta, headers=h['medico'])).json()
    assert detalle['informe_publicado'] is None
    assert 'BORRADOR PRIVADO' not in str(detalle)
    assert 'url_archivo' not in detalle['imagenes'][0]
    assert (await c.get(f"{ruta}/archivos/{s['archivo']}", headers=h['medico'])).status_code == 200
    a, cuerpo = await estimar(s)
    assert a['edad_osea_meses'] == 122 and a['edad_cronologica_meses'] == 120
    repetida = await c.post(ruta + '/estimaciones', json=cuerpo, headers=h['medico'])
    assert repetida.json()['id'] == a['id']
    s['modelo'].assert_called_once()
    revision = f"{ruta}/estimaciones/{a['id']}/revision"
    for rol in ('rayos_x', 'laboratorio'):
        assert (await c.get(BASE, headers=h[rol])).status_code == 403
        assert (await c.get(ruta, headers=h[rol])).status_code == 403
        assert (await c.get(f"{ruta}/archivos/{s['archivo']}", headers=h[rol])).status_code == 403
        assert (await c.post(ruta + '/estimaciones', json=cuerpo, headers=h[rol])).status_code == 403
        assert (await c.post(revision, json={'version': 0, 'decision': 'aceptada_como_propuesta'}, headers=h[rol])).status_code == 403
    corregida = {'version': 0, 'decision': 'corregida', 'motivo': 'Lectura ficticia para verificar el flujo', 'edad_corregida_meses': 120}
    r = await c.post(revision, json=corregida, headers=h['medico'])
    assert r.status_code == 200, r.text
    assert r.json()['revisiones'][0]['edad_corregida_meses'] == 120
    assert (await c.post(revision, json=corregida, headers=h['medico'])).status_code == 409
    r2 = await c.post(revision, json={'version': 1, 'decision': 'rechazada', 'motivo': 'Segunda revisión ficticia'}, headers=h['medico'])
    assert r2.status_code == 200, r2.text
    assert [r['decision'] for r in r2.json()['revisiones']] == ['rechazada', 'corregida']
    recarga = (await c.get(ruta, headers=h['medico'])).json()
    assert len(recarga['analisis'][0]['revisiones']) == 2
    assert await s['db'].scalar(text('SELECT estado FROM estudio_solicitado WHERE id=:e'), {'e': e}) == 'resultado_en_preparacion'
    assert await s['db'].scalar(text('SELECT descripcion_texto FROM informe_imagen WHERE estudio_id=:e'), {'e': e}) == 'BORRADOR PRIVADO'
    # La base impide editar o eliminar revisiones históricas.
    async with s['db'].begin_nested() as savepoint:
        with pytest.raises(Exception, match='históricas'):
            await s['db'].execute(text('DELETE FROM edad_osea_revision WHERE analisis_id=CAST(:a AS uuid)'), {'a': a['id']})
        await savepoint.rollback()


@pytest.mark.parametrize('cambio', ['sexo', 'retirada', 'fecha', 'lateralidad'])
async def test_cambio_de_entrada_invalida_revision_y_marca_historial(estudio, cambio):
    s = estudio
    a, _ = await estimar(s)
    if cambio == 'sexo':
        await s['db'].execute(text("UPDATE paciente SET sexo='M' WHERE id=:p"), {'p': s['paciente']})
    elif cambio == 'retirada':
        r = await s['c'].post(f"/imagenes/radiologia/estudios/{s['e']}/imagenes/{s['archivo']}/retirar", headers=s['h']['rayos_x'], json={'motivo': 'Retirada ficticia'})
        assert r.status_code == 200
    elif cambio == 'fecha':
        await s['db'].execute(text("UPDATE radiologia_adquisicion SET fecha_hora_adquisicion=fecha_hora_adquisicion + interval '1 day' WHERE estudio_id=:e"), {'e': s['e']})
    else:
        await s['db'].execute(text("UPDATE radiologia_adquisicion SET lateralidad_realizada='derecha' WHERE estudio_id=:e"), {'e': s['e']})
    ruta = f"{BASE}/{s['e']}"
    assert (await s['c'].get(ruta, headers=s['h']['medico'])).json()['analisis'][0]['vigente'] is False
    r = await s['c'].post(f"{ruta}/estimaciones/{a['id']}/revision", headers=s['h']['medico'],
                         json={'version': 0, 'decision': 'aceptada_como_propuesta'})
    assert r.status_code == 409, r.text


async def test_correccion_invalida_no_se_guarda(estudio):
    a, _ = await estimar(estudio)
    ruta = f"{BASE}/{estudio['e']}/estimaciones/{a['id']}/revision"
    for cuerpo in [
        {'version': 0, 'decision': 'corregida', 'motivo': 'Lectura'},
        {'version': 0, 'decision': 'rechazada', 'motivo': ' '},
        {'version': 0, 'decision': 'aceptada_como_propuesta', 'edad_corregida_meses': 120},
        {'version': 0, 'decision': 'corregida', 'motivo': 'Lectura', 'edad_corregida_meses': 120.5},
    ]:
        r = await estudio['c'].post(ruta, headers=estudio['h']['medico'], json=cuerpo)
        assert r.status_code == 422, r.text


async def test_otro_medico_consulta_placas_pero_no_revisa_estimacion_ajena(estudio):
    s = estudio
    a, _ = await estimar(s)
    usuario = await s['db'].scalar(text("SELECT id FROM usuario WHERE identificador_acceso LIKE 'rayos_x%' AND id IN (SELECT created_by FROM informe_imagen WHERE estudio_id=:e)"), {'e': s['e']})
    await s['db'].execute(text("UPDATE usuario SET rol_id=(SELECT id FROM rol WHERE codigo='medico') WHERE id=:u"), {'u': usuario})
    await s['db'].execute(text("INSERT INTO medico(trabajador_id,matricula_profesional,activo) SELECT trabajador_id,:m,true FROM usuario WHERE id=:u"), {'u': usuario, 'm': 'FICTICIO-' + uuid4().hex})
    # El JWT usa sub; usuario_actual recupera el rol vigente desde la base.
    h = s['h']['rayos_x']
    ruta = f"{BASE}/{s['e']}"
    r = await s['c'].get(ruta, headers=h)
    assert r.status_code == 200, r.text
    assert r.json()['analisis'] == []
    r = await s['c'].post(f"{ruta}/estimaciones/{a['id']}/revision", json={'version': 0, 'decision': 'aceptada_como_propuesta'}, headers=h)
    assert r.status_code == 404
    await s['db'].execute(text('UPDATE medico SET activo=false WHERE trabajador_id=(SELECT trabajador_id FROM usuario WHERE id=:u)'), {'u': usuario})
    assert (await s['c'].get(ruta, headers=h)).status_code == 404
    assert (await s['c'].get(BASE, headers=h)).json()['estudios'] == []


async def test_no_persiste_prediccion_si_cambian_datos_durante_inferencia(estudio, monkeypatch):
    from app.imagenes.presentation import router_edad_osea
    s = estudio

    async def cambiar_durante_inferencia(imagen, sexo):
        await s['db'].execute(text("UPDATE paciente SET sexo='M' WHERE id=:p"), {'p': s['paciente']})
        return 122

    monkeypatch.setattr(router_edad_osea, 'predecir', cambiar_durante_inferencia)
    r = await s['c'].post(f"{BASE}/{s['e']}/estimaciones", headers=s['h']['medico'],
                         json={'archivo_id': s['archivo'], 'confirma_placa': True, 'clave': str(uuid4())})
    assert r.status_code == 409, r.text
    assert await s['db'].scalar(text('SELECT count(*) FROM edad_osea_analisis WHERE estudio_id=:e'), {'e': s['e']}) == 0
