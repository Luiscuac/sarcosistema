export function valoresTexto(datos = {}) {
  return {
    enfermedades_cronicas: (datos.enfermedades_cronicas || []).join('\n'),
    condiciones_cardiacas: (datos.condiciones_cardiacas || []).join('\n'),
    cirugias: (datos.cirugias || []).join('\n'),
    organos_faltantes: (datos.organos_faltantes || []).join('\n'),
    medicamentos_permanentes: (datos.medicamentos_permanentes || []).join('\n'),
    otros: datos.otros || '',
  }
}

export function listasDesdeTexto(texto) {
  const vistos = new Set()
  return String(texto || '').split('\n').map(valor => valor.trim()).filter(valor => {
    const clave = valor.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()
    if (!clave || vistos.has(clave)) return false
    vistos.add(clave)
    return valor.length <= 300
  })
}
