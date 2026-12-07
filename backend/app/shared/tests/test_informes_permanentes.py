import json
from uuid import uuid4

import pytest
from fastapi import Response

from app.accesos.domain.entities import Usuario
from app.accesos.presentation.dependencies.current_user import usuario_actual
from app.config.database import get_db
from app.main import app
from app.shared.presentation import informes_permanentes


class ResultadoConsulta:
    def __init__(self, valor):
        self.valor = valor

    def scalar_one_or_none(self):
        return self.valor

    def scalar_one(self):
        return self.valor


class BaseFalsa:
    def __init__(self):
        self.enlace_id = None
        self.inserciones = 0
        self.copia = None

    async def execute(self, consulta, parametros):
        sql = str(consulta)
        if 'INSERT INTO public.informe_enlace_permanente' in sql:
            self.inserciones += 1
            self.enlace_id = parametros['id']
            self.copia = parametros['copia']
            return ResultadoConsulta(None)
        return ResultadoConsulta(self.enlace_id)


class ResultadoMapeado:
    def __init__(self, fila):
        self.fila = fila

    def mappings(self):
        return self

    def one_or_none(self):
        return self.fila


class BaseDescargaFalsa:
    def __init__(self, fila):
        self.fila = fila

    async def execute(self, _consulta, _parametros):
        return ResultadoMapeado(self.fila)


@pytest.mark.asyncio
async def test_guardar_enlace_es_idempotente_y_conserva_la_copia(monkeypatch):
    copia = {'id': 12, 'motivo': 'informe ficticio finalizado'}

    async def cargar(_tipo, _identificador, _db, _usuario=None):
        return 'version-1', copia

    monkeypatch.setattr(informes_permanentes, '_cargar_informe', cargar)
    db = BaseFalsa()

    primero = await informes_permanentes.guardar_enlace_permanente('consulta', 12, db)
    segundo = await informes_permanentes.guardar_enlace_permanente('consulta', 12, db)

    assert primero == segundo
    assert db.inserciones == 1
    assert json.loads(db.copia) == copia


@pytest.mark.asyncio
async def test_boton_puede_crear_el_enlace_que_faltaba(client, monkeypatch):
    usuario = Usuario(9, 'medico_ficticio', 'medico', True)
    app.dependency_overrides[usuario_actual] = lambda: usuario
    app.dependency_overrides[get_db] = lambda: object()
    token = str(uuid4())
    llamadas = []

    async def guardar(tipo, identificador, _db, usuario_actual):
        llamadas.append((tipo, identificador, usuario_actual.id))
        return token

    monkeypatch.setattr(informes_permanentes, 'guardar_enlace_permanente', guardar)
    try:
        respuesta = await client.post('/informes/consulta/12/enlace-permanente')
    finally:
        app.dependency_overrides.clear()

    assert respuesta.status_code == 200
    assert respuesta.json() == {'token': token}
    assert llamadas == [('consulta', 12, usuario.id)]


@pytest.mark.asyncio
async def test_enlace_publico_devuelve_solo_la_copia_guardada(monkeypatch):
    token = uuid4()
    copia = {'id': 12, 'motivo': 'informe ficticio finalizado'}
    fila = {
        'id': token, 'tipo': 'consulta', 'referencia_id': 12,
        'version_clave': '12', 'copia_informe': copia,
    }

    async def cargar(_tipo, _identificador, _db, _usuario=None):
        return '12', copia

    monkeypatch.setattr(informes_permanentes, '_cargar_informe', cargar)
    respuesta = Response()
    resultado = await informes_permanentes.obtener_informe_permanente(
        str(token), respuesta, BaseDescargaFalsa(fila),
    )

    assert resultado == {'tipo': 'consulta', 'informe': copia}
    assert respuesta.headers['Cache-Control'] == 'no-store, private'
    assert respuesta.headers['Referrer-Policy'] == 'no-referrer'
