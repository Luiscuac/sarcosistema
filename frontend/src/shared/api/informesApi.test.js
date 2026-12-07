import test from 'node:test'
import assert from 'node:assert/strict'
import api from './httpClient.js'
import { obtenerEnlaceInformePermanente } from './informesApi.js'

globalThis.sessionStorage ??= { getItem: () => null }

test('usa el enlace QR guardado sin crear otro', async () => {
  const llamadas = []
  const adapterAnterior = api.defaults.adapter
  api.defaults.adapter = async config => {
    llamadas.push(config.method)
    return {
      data: { token: 'token-guardado' }, status: 200, statusText: 'OK',
      headers: {}, config,
    }
  }

  try {
    assert.deepEqual(await obtenerEnlaceInformePermanente('consulta', 12), { token: 'token-guardado' })
    assert.deepEqual(llamadas, ['get'])
  } finally {
    api.defaults.adapter = adapterAnterior
  }
})

test('crea el QR al pulsarlo cuando el informe antiguo todavia no tiene enlace', async () => {
  const llamadas = []
  const adapterAnterior = api.defaults.adapter
  api.defaults.adapter = async config => {
    llamadas.push(config.method)
    if (config.method === 'get') {
      throw Object.assign(new Error('No existe el enlace'), {
        config, response: { status: 404, data: { detail: 'No existe el enlace' }, headers: {} },
      })
    }
    return {
      data: { token: 'token-creado' }, status: 200, statusText: 'OK',
      headers: {}, config,
    }
  }

  try {
    assert.deepEqual(await obtenerEnlaceInformePermanente('laboratorio', 24), { token: 'token-creado' })
    assert.deepEqual(llamadas, ['get', 'post'])
  } finally {
    api.defaults.adapter = adapterAnterior
  }
})

test('no intenta crear un enlace ante errores distintos a que falte el QR', async () => {
  const adapterAnterior = api.defaults.adapter
  let llamadas = 0
  api.defaults.adapter = async config => {
    llamadas += 1
    throw Object.assign(new Error('Sin permiso'), {
      config, response: { status: 403, data: { detail: 'Sin permiso' }, headers: {} },
    })
  }

  try {
    await assert.rejects(obtenerEnlaceInformePermanente('consulta', 99), /Sin permiso/)
    assert.equal(llamadas, 1)
  } finally {
    api.defaults.adapter = adapterAnterior
  }
})
