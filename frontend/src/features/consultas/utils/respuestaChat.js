export function bloquesRespuesta(texto = '') {
  let textoPlano = String(texto).replace(/\r/g, '').trim()
  if (textoPlano.startsWith('```')) {
    textoPlano = textoPlano.replace(/^```(?:json|markdown|text)?\s*/i, '').replace(/\s*```$/, '')
  }
  if (textoPlano.startsWith('{') || textoPlano.startsWith('[')) {
    try {
      const valor = JSON.parse(textoPlano)
      if (valor && typeof valor === 'object' && typeof valor.respuesta === 'string') {
        textoPlano = valor.respuesta
      } else if (Array.isArray(valor)) {
        textoPlano = valor.map(item => `- ${typeof item === 'string' ? item : JSON.stringify(item)}`).join('\n')
      } else if (valor && typeof valor === 'object') {
        textoPlano = Object.entries(valor).map(([clave, contenido]) => {
          const titulo = clave.replace(/_/g, ' ').replace(/^./, letra => letra.toUpperCase())
          if (Array.isArray(contenido)) {
            return `## ${titulo}\n${contenido.map(item => `- ${typeof item === 'string' ? item : JSON.stringify(item)}`).join('\n')}`
          }
          if (contenido && typeof contenido === 'object') {
            return `## ${titulo}\n${Object.entries(contenido).map(([subclave, subcontenido]) =>
              `- **${subclave.replace(/_/g, ' ').replace(/^./, letra => letra.toUpperCase())}:** ${subcontenido}`
            ).join('\n')}`
          }
          return `## ${titulo}\n${contenido}`
        }).join('\n\n')
      }
    } catch {
      // Conserva el texto original si no es JSON válido.
    }
  }
  const bloques = []
  let listaActual = null

  const cerrarLista = () => {
    if (listaActual) {
      bloques.push(listaActual)
      listaActual = null
    }
  }

  for (const lineaOriginal of textoPlano.split('\n')) {
    const linea = lineaOriginal.trim()
    if (!linea) {
      cerrarLista()
      continue
    }

    const encabezadoMarkdown = linea.match(/^#{1,3}\s+(.+)$/)
    if (encabezadoMarkdown) {
      cerrarLista()
      bloques.push({ tipo: 'titulo', nivel: linea.match(/^#+/)[0].length, texto: encabezadoMarkdown[1] })
      continue
    }

    const viñeta = linea.match(/^[-*]\s+(.+)$/)
    if (viñeta) {
      if (!listaActual) listaActual = { tipo: 'lista', items: [] }
      listaActual.items.push(viñeta[1])
      continue
    }

    const enumeracion = linea.match(/^(\d+)\.\s+(.+)$/)
    if (enumeracion) {
      if (!listaActual || listaActual.tipo !== 'ordenada') {
        cerrarLista()
        listaActual = { tipo: 'ordenada', items: [] }
      }
      listaActual.items.push(enumeracion[2])
      continue
    }

    cerrarLista()
    if (/^.{1,80}:$/.test(linea)) {
      bloques.push({ tipo: 'subtitulo', texto: linea.slice(0, -1) })
    } else {
      bloques.push({ tipo: 'parrafo', texto: linea })
    }
  }

  cerrarLista()
  return bloques
}

export function fragmentosNegrita(texto = '') {
  const fragmentos = []
  const expresion = /\*\*(.+?)\*\*/g
  let ultimoIndice = 0
  let coincidencia

  while ((coincidencia = expresion.exec(String(texto))) !== null) {
    if (coincidencia.index > ultimoIndice) {
      fragmentos.push({ tipo: 'texto', texto: texto.slice(ultimoIndice, coincidencia.index) })
    }
    fragmentos.push({ tipo: 'negrita', texto: coincidencia[1] })
    ultimoIndice = coincidencia.index + coincidencia[0].length
  }
  if (ultimoIndice < texto.length) {
    fragmentos.push({ tipo: 'texto', texto: texto.slice(ultimoIndice) })
  }
  return fragmentos
}
