import { test } from 'node:test'
import assert from 'node:assert/strict'
import { claveBorradorConsulta, guardarBorradorConsulta, leerBorradorConsulta } from './borradorConsulta.js'

test('recupera texto, datos parciales y clave de envío solo para el mismo usuario y paciente', () => {
  const datos = new Map()
  const storage = { setItem: (k, v) => datos.set(k, v), getItem: k => datos.get(k) }
  const clave = claveBorradorConsulta(7, 10)
  const borrador = { form: { motivo_consulta: 'Prueba ficticia', presion: '120/' },
    claveEnvio: 'mismo-envio', seccion: 2, origen: { motivo_consulta: 'ia' }, revisionesIA: [] }
  assert.equal(guardarBorradorConsulta(storage, clave, borrador), true)
  const leido = leerBorradorConsulta(storage, clave)
  assert.deepEqual({ ...leido, form: { motivo_consulta: leido.form.motivo_consulta, presion: leido.form.presion } }, borrador)
  assert.equal(leido.form.diagnostico_principal, '')
  assert.equal(leerBorradorConsulta(storage, claveBorradorConsulta(8, 10)), null)
  assert.equal(leerBorradorConsulta(storage, claveBorradorConsulta(7, 11)), null)
  datos.delete(clave)
  assert.equal(leerBorradorConsulta(storage, clave), null)
})

test('comunica un fallo de guardado y tolera datos ilegibles', () => {
  const storage = { setItem: () => { throw Error('Cuota excedida') }, getItem: () => 'inválido' }
  assert.equal(guardarBorradorConsulta(storage, 'clave', {}), false)
  assert.equal(leerBorradorConsulta(storage, 'clave'), null)
})
