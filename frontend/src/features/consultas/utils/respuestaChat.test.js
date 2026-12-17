import test from 'node:test'
import assert from 'node:assert/strict'
import { bloquesRespuesta, fragmentosNegrita } from './respuestaChat.js'

test('convierte títulos, subtítulos y viñetas en bloques legibles', () => {
  const bloques = bloquesRespuesta('## Resumen clínico\n\nDatos relevantes:\n- **Alergia:** penicilina\n- Hipertensión')

  assert.deepEqual(bloques, [
    { tipo: 'titulo', nivel: 2, texto: 'Resumen clínico' },
    { tipo: 'subtitulo', texto: 'Datos relevantes' },
    { tipo: 'lista', items: ['**Alergia:** penicilina', 'Hipertensión'] },
  ])
})

test('separa texto normal y fragmentos destacados', () => {
  assert.deepEqual(
    fragmentosNegrita('Glucosa: **95 mg/dL** hoy'),
    [
      { tipo: 'texto', texto: 'Glucosa: ' },
      { tipo: 'negrita', texto: '95 mg/dL' },
      { tipo: 'texto', texto: ' hoy' },
    ],
  )
})

test('convierte una respuesta JSON a texto sin mostrar llaves', () => {
  const bloques = bloquesRespuesta('{"respuesta":"Las últimas consultas muestran evolución favorable."}')

  assert.deepEqual(bloques, [
    { tipo: 'parrafo', texto: 'Las últimas consultas muestran evolución favorable.' },
  ])
})
