import { formularioInicial, grupos } from './formulario.js'

export const claveBorradorConsulta = (usuario, paciente) => `sarco:consulta:v1:${usuario}:${paciente}`

export function leerBorradorConsulta(storage, clave) {
  try {
    const borrador = JSON.parse(storage.getItem(clave))
    if (typeof borrador?.claveEnvio !== 'string' || !borrador.form) return null
    const form = formularioInicial()
    for (const campo of Object.keys(form)) {
      if (typeof borrador.form[campo] === 'string') form[campo] = borrador.form[campo]
    }
    return {
      form,
      claveEnvio: borrador.claveEnvio,
      seccion: Number.isInteger(borrador.seccion) && borrador.seccion >= 0 && borrador.seccion < grupos.length
        ? borrador.seccion : 0,
      origen: borrador.origen ?? {},
      revisionesIA: Array.isArray(borrador.revisionesIA) ? borrador.revisionesIA : [],
    }
  } catch {
    return null
  }
}

export function guardarBorradorConsulta(storage, clave, borrador) {
  try {
    storage.setItem(clave, JSON.stringify(borrador))
    return true
  } catch {
    return false
  }
}
