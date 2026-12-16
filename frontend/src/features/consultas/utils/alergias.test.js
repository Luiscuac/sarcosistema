import { test } from 'node:test'
import assert from 'node:assert/strict'
import { alergiasEnReceta } from './alergias.js'

test('detecta un principio activo registrado en cualquier medicamento de la receta', () => {
  assert.deepEqual(alergiasEnReceta(['Amoxicilina'], [
    { nombre_generico: 'Paracetamol' }, { nombre_generico: '  AMÓXICILINA / ácido clavulánico ' },
  ]), ['Amoxicilina'])
})

test('evita confundir nombres parecidos y admite antecedentes desconocidos', () => {
  assert.deepEqual(alergiasEnReceta(['Metformina'], [{ nombre_generico: 'MetforminaX' }]), [])
  assert.deepEqual(alergiasEnReceta(null, [{ nombre_generico: 'Metformina' }]), [])
})
