import test from 'node:test'
import assert from 'node:assert/strict'
import { listasDesdeTexto, valoresTexto } from '../utils/datosRelevantes.js'

test('convierte datos relevantes entre listas y texto conservando el orden', () => {
  const datos = {
    enfermedades_cronicas: ['Diabetes', 'Hipertensión'],
    condiciones_cardiacas: ['Arritmia'],
    cirugias: ['Apendicectomía'],
    organos_faltantes: ['Riñón izquierdo'],
    medicamentos_permanentes: ['Losartán'],
    otros: 'Cuidados ficticios',
  }

  assert.equal(valoresTexto(datos).enfermedades_cronicas, 'Diabetes\nHipertensión')
  assert.deepEqual(listasDesdeTexto('Diabetes\n  Diabetes \nHipertensión'), ['Diabetes', 'Hipertensión'])
})
