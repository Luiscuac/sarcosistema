import test from 'node:test'
import assert from 'node:assert/strict'
import { Buffer } from 'node:buffer'
import { QueryClient } from '@tanstack/react-query'
import { actualizarSesion, datosDelToken, destinoDeReingreso, estadoSesion, INACTIVIDAD_MS, AVISO_MS } from './sesion.js'

function almacenamiento() {
  const items = new Map([['token', 'sesion-ficticia-anterior']])
  return { getItem: k => items.get(k), setItem: (k, v) => items.set(k, v), removeItem: k => items.delete(k) }
}

for (const token of [null, 'otra-sesion-ficticia']) {
  test(`cambio de sesión borra caché clínica (${token === null ? 'salir' : 'entrar'})`, () => {
    const queryClient = new QueryClient()
    const storage = almacenamiento()
    queryClient.setQueryData(['consultas', 'detalle', 1], { motivo_consulta: 'Dato ficticio previo' })
    actualizarSesion(queryClient, storage, token)
    assert.equal(queryClient.getQueryData(['consultas', 'detalle', 1]), undefined)
    assert.equal(queryClient.getQueryCache().getAll().length, 0)
    assert.equal(storage.getItem('token'), token ?? undefined)
  })
}

test('una petición anterior que termina tarde no repuebla caché tras salir', async () => {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  let terminar
  const pendiente = queryClient.fetchQuery({ queryKey: ['consultas', 'previa'],
    queryFn: () => new Promise(resolve => { terminar = resolve }) }).catch(() => {})
  actualizarSesion(queryClient, almacenamiento(), null)
  terminar({ sintomas: 'Dato ficticio de otra sesión' })
  await pendiente
  assert.equal(queryClient.getQueryData(['consultas', 'previa']), undefined)
})

test('advierte durante el último minuto, reinicia con actividad y vence al agotarse el tiempo', () => {
  const inicio = 1000
  const aviso = inicio + INACTIVIDAD_MS - AVISO_MS
  assert.equal(estadoSesion(aviso - 1, inicio, Infinity).segundos, null)
  assert.equal(estadoSesion(aviso, inicio, Infinity).segundos, 60)
  assert.equal(estadoSesion(aviso + 1000, inicio, Infinity).segundos, 59)
  assert.equal(estadoSesion(aviso, aviso, Infinity).segundos, null)
  assert.equal(estadoSesion(inicio + INACTIVIDAD_MS, inicio, Infinity).motivo, 'inactividad')
})

test('respeta el vencimiento firmado y solo permite retomar la ruta interna de la misma cuenta', () => {
  const expiracion = 3600
  const token = `jwt.${Buffer.from(JSON.stringify({ sub: '7', exp: expiracion })).toString('base64url')}.firma`
  const { usuario, vence } = datosDelToken(token)
  assert.equal(usuario, '7')
  assert.equal(estadoSesion(vence, vence - 1, vence).motivo, 'vencida')
  const ubicacion = { pathname: '/consultas/pacientes/10/nueva', search: '', hash: '' }
  assert.deepEqual(destinoDeReingreso({ usuario, ubicacion }, 7), ubicacion)
  assert.equal(destinoDeReingreso({ usuario, ubicacion }, 8), null)
  assert.equal(destinoDeReingreso({ usuario, ubicacion: { pathname: '//externo' } }, 7), null)
})
