const normalizar = nombre => nombre.toLowerCase().normalize('NFD').replace(/\p{M}/gu, '').trim().replace(/\s+/g, ' ')

export function alergiasEnReceta(alergias, medicamentos) {
  const componentes = new Set(medicamentos.flatMap(({ nombre_generico: nombre }) =>
    [nombre, ...nombre.split(/[+/]/)].map(normalizar)))
  return (alergias ?? []).filter(nombre => componentes.has(normalizar(nombre)))
}
