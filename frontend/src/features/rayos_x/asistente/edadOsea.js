export function edadEnTexto(meses) {
  if (!Number.isInteger(meses) || meses < 0) return 'No disponible'
  const anos = Math.floor(meses / 12)
  const resto = meses % 12
  return [anos ? `${anos} ${anos === 1 ? 'año' : 'años'}` : '', resto || !anos ? `${resto} ${resto === 1 ? 'mes' : 'meses'}` : ''].filter(Boolean).join(' y ')
}

export function validarRevisionEdadOsea(decision, motivo, meses) {
  if (!['aceptada_como_propuesta', 'corregida', 'rechazada'].includes(decision)) return 'Selecciona tu valoración.'
  if (decision !== 'aceptada_como_propuesta' && !motivo.trim()) return 'Explica el motivo de tu valoración.'
  if (decision === 'corregida' && (meses === '' || !Number.isInteger(Number(meses)) || Number(meses) < 0 || Number(meses) > 239)) return 'Introduce tu estimación en meses enteros, de 0 a 239.'
  return ''
}

export const DECISIONES_EDAD = {
  aceptada_como_propuesta: 'Aceptada como apoyo', corregida: 'Corregida por el médico', rechazada: 'Descartada',
}
