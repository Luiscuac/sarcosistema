import test from 'node:test'
import assert from 'node:assert/strict'
import { edadEnTexto, validarRevisionEdadOsea } from './edadOsea.js'

test('edades se muestran en años y meses, incluido cero', () => {
  assert.equal(edadEnTexto(122), '10 años y 2 meses')
  assert.equal(edadEnTexto(12), '1 año')
  assert.equal(edadEnTexto(1), '1 mes')
  assert.equal(edadEnTexto(0), '0 meses')
  assert.equal(edadEnTexto(null), 'No disponible')
})

test('la corrección necesita edad en meses enteros y motivo', () => {
  for (const meses of ['', '-1', '240', '12.5', 'abc']) assert.ok(validarRevisionEdadOsea('corregida', 'Lectura manual', meses))
  assert.ok(validarRevisionEdadOsea('corregida', ' ', '120'))
  assert.equal(validarRevisionEdadOsea('corregida', 'Lectura manual', '120'), '')
})

test('aceptar no requiere corregir; descartar requiere motivo', () => {
  assert.equal(validarRevisionEdadOsea('aceptada_como_propuesta', '', ''), '')
  assert.ok(validarRevisionEdadOsea('rechazada', '', ''))
  assert.equal(validarRevisionEdadOsea('rechazada', 'Placa no adecuada', ''), '')
  assert.ok(validarRevisionEdadOsea('', '', ''))
})
