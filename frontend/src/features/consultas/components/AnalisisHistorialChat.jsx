import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { analizarHistorialConsultas, obtenerConversacionesAnalisis } from '../api/consultasApi.js'
import RespuestaChatFormateada from './RespuestaChatFormateada.jsx'

function rutaFuente(fuente, pacienteId) {
  switch (fuente.tipo) {
    case 'dato_relevante': return `/consultas/pacientes/${pacienteId}?seccion=relevantes`
    case 'consulta': return `/consultas/${fuente.id}`
    case 'laboratorio': return fuente.solicitud_id
      ? `/consultas/pacientes/${pacienteId}/laboratorio/${fuente.solicitud_id}/informe` : null
    case 'ecografia': return `/consultas/pacientes/${pacienteId}/ecografias/${fuente.id}/informe`
    case 'rayos_x': return `/consultas/pacientes/${pacienteId}/rayos-x/${fuente.estudio_id || fuente.id}/informe`
    case 'rayos_x_externo': return fuente.estudio_id
      ? `/consultas/pacientes/${pacienteId}/rayos-x/${fuente.estudio_id}/informe`
      : null
    case 'receta_enfermeria': return `/consultas/pacientes/${pacienteId}/recetas/${fuente.id}`
    case 'receta_farmacia': return null
    default: return null
  }
}

export default function AnalisisHistorialChat({ pacienteId }) {
  const [pregunta, setPregunta] = useState('')
  const [conversaciones, setConversaciones] = useState([
    { id: 'conversacion-inicial', titulo: 'Nueva conversación', mensajes: [] },
  ])
  const [conversacionActivaId, setConversacionActivaId] = useState('conversacion-inicial')
  const [cargando, setCargando] = useState(false)
  const [cargandoConversaciones, setCargandoConversaciones] = useState(true)
  const [error, setError] = useState('')
  const mensajesRef = useRef(null)
  const conversacionActiva = conversaciones.find(({ id }) => id === conversacionActivaId)
  const mensajes = conversacionActiva?.mensajes ?? []

  useEffect(() => {
    const contenedor = mensajesRef.current
    if (contenedor) contenedor.scrollTop = contenedor.scrollHeight
  }, [conversacionActivaId, mensajes.length])

  useEffect(() => {
    let vigente = true
    setCargandoConversaciones(true)
    setConversaciones([])
    setConversacionActivaId('')
    setError('')
    obtenerConversacionesAnalisis(pacienteId).then((guardadas) => {
      if (!vigente) return
      const cargadas = guardadas.map((conversacion) => ({
        id: conversacion.id, persistidaId: conversacion.id,
        titulo: conversacion.titulo, mensajes: conversacion.mensajes,
      }))
      const lista = cargadas.length ? cargadas : [
        { id: `nueva-${Date.now()}`, persistidaId: null, titulo: 'Nueva conversación', mensajes: [] },
      ]
      setConversaciones(lista)
      setConversacionActivaId(lista[0].id)
      setError('')
    }).catch(() => {
      if (vigente) setError('No se pudo cargar el historial de conversaciones.')
    }).finally(() => { if (vigente) setCargandoConversaciones(false) })
    return () => { vigente = false }
  }, [pacienteId])

  const nuevaConversacion = () => {
    if (cargando) return
    const actual = conversaciones.find(({ id }) => id === conversacionActivaId)
    if (actual && actual.mensajes.length === 0) return
    const id = `nueva-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`
    setConversaciones((actuales) => [{ id, persistidaId: null, titulo: 'Nueva conversación', mensajes: [] }, ...actuales])
    setConversacionActivaId(id)
    setPregunta('')
    setError('')
  }

  const enviar = async (evento) => {
    evento.preventDefault()
    const texto = pregunta.trim()
    if (texto.length < 2 || cargando) return
    const idConversacion = conversacionActivaId
    const persistidaId = conversacionActiva?.persistidaId ?? null
    const mensajeUsuarioId = `usuario-${Date.now()}`
    const mensajePendienteId = `pendiente-${Date.now()}`
    setPregunta('')
    setError('')
    setCargando(true)
    setConversaciones((actuales) => actuales.map((conversacion) => conversacion.id === idConversacion
      ? { ...conversacion,
        titulo: conversacion.mensajes.length === 0 ? texto.slice(0, 38) : conversacion.titulo,
        mensajes: [...conversacion.mensajes,
          { id: mensajeUsuarioId, role: 'user', content: texto },
          { id: mensajePendienteId, role: 'assistant', content: 'Analizando tu pregunta y preparando la respuesta…', pendiente: true },
        ],
      }
      : conversacion))
    try {
      const resultado = await analizarHistorialConsultas(pacienteId, texto, persistidaId)
      const respuesta = {
        role: 'assistant', content: resultado.respuesta, fuentes: resultado.fuentes,
        fuentesGuias: resultado.fuentes_guias ?? [],
        consultasAnalizadas: resultado.fuentes_analizadas ?? resultado.consultas_analizadas,
        consultasRelevantes: resultado.fuentes_relevantes ?? resultado.consultas_relevantes,
        consultasDisponibles: resultado.fuentes_disponibles ?? resultado.consultas_disponibles,
        contextoRecortado: resultado.contexto_recortado,
      }
      setConversaciones((actuales) => actuales.map((conversacion) => conversacion.id === idConversacion
        ? { ...conversacion, id: resultado.conversacion_id,
          persistidaId: resultado.conversacion_id,
          mensajes: conversacion.mensajes.map((mensaje) => mensaje.id === mensajePendienteId
            ? respuesta : mensaje),
        }
        : conversacion))
      setConversacionActivaId(resultado.conversacion_id)
    } catch {
      setConversaciones((actuales) => actuales.map((conversacion) => conversacion.id === idConversacion
        ? { ...conversacion, mensajes: conversacion.mensajes.filter((mensaje) =>
          mensaje.id !== mensajeUsuarioId && mensaje.id !== mensajePendienteId) }
        : conversacion))
      setPregunta(texto)
      setError('No se pudo analizar el historial. Comprueba que Ollama esté disponible y vuelve a intentarlo.')
    } finally {
      setCargando(false)
    }
  }
  return <div className="med-chat-workspace">
    <aside className="med-chat-history" aria-label="Historial de conversaciones">
      <div className="med-chat-history-heading"><strong>Conversaciones</strong><small>guardadas</small></div>
      <button type="button" className="med-chat-new" onClick={nuevaConversacion} disabled={cargando || cargandoConversaciones}>＋ Nueva conversación</button>
      <nav className="med-chat-history-list" aria-label="Seleccionar conversación">
        {conversaciones.map((conversacion) => <button key={conversacion.id} type="button"
          className={conversacion.id === conversacionActivaId ? 'active' : ''}
          aria-current={conversacion.id === conversacionActivaId ? 'page' : undefined}
          disabled={cargando || cargandoConversaciones}
          onClick={() => { setConversacionActivaId(conversacion.id); setPregunta(''); setError('') }}>
          <span aria-hidden="true">◷</span>{conversacion.titulo}
        </button>)}
      </nav>
    </aside>
    <section className="med-history-chat" aria-labelledby="history-chat-title">
    <div className="med-chat-heading"><div><p className="med-eyebrow">ASISTENTE LOCAL · QWEN</p><h2 id="history-chat-title">Análisis del historial</h2></div></div>
    <p className="med-chat-scope">Analiza consultas, resultados e informes publicados y recetas registradas. Solo utiliza el texto de los informes; no analiza las imágenes.</p>
    <div className="med-chat-messages" aria-live="polite" ref={mensajesRef}>
      {mensajes.length === 0 && <div className="med-chat-empty"><span aria-hidden="true">✳</span><p>Explora la evolución clínica con una pregunta</p><small>Por ejemplo: «¿Qué síntomas se repiten en sus consultas?»</small></div>}
      {mensajes.map((mensaje, index) => mensaje.role === 'user'
        ? <div className="med-chat-message med-chat-message-user" key={`${index}-${mensaje.content}`}><span className="med-chat-avatar">M</span><p>{mensaje.content}</p></div>
        : mensaje.pendiente ? <div className="med-chat-thinking" role="status" key={mensaje.id}><span className="med-chat-avatar" aria-hidden="true">IA</span>{mensaje.content}</div>
        : <div className="med-chat-message med-chat-message-assistant" key={`${index}-${mensaje.content}`}><span className="med-chat-avatar" aria-hidden="true">✳</span><div><RespuestaChatFormateada texto={mensaje.content} />{(mensaje.fuentes || mensaje.fuentesGuias?.length > 0) && <div className="med-chat-sources"><strong>Fuentes relevantes incluidas: {mensaje.consultasAnalizadas} de {mensaje.consultasRelevantes} · {mensaje.consultasDisponibles} en el historial</strong>
          {mensaje.contextoRecortado && <span>El contexto alcanzó su límite; algunas fuentes relevantes quedaron fuera.</span>}
          {(mensaje.fuentes || []).map((fuente) => {
            const destino = rutaFuente(fuente, pacienteId)
            const etiqueta = `${fuente.titulo || fuente.tipo} | ${fuente.referencia || `#${fuente.id}`} | ${fuente.fecha ? new Date(fuente.fecha).toLocaleDateString() : 'Fecha sin registrar'}${fuente.motivo ? ` | ${fuente.motivo}` : ''}`
            return <article className="med-chat-source" key={fuente.clave || `${fuente.tipo}:${fuente.id}`}>
              {destino
                ? <Link className="med-chat-source-link" to={destino}>{etiqueta}</Link>
                : <span>{etiqueta}</span>}
              {fuente.extracto && <details className="med-chat-source-excerpt">
                <summary>Ver extracto utilizado</summary>
                <p>{fuente.extracto}</p>
              </details>}
            </article>
          })}
          {mensaje.fuentesGuias?.length > 0 && <><strong>Guías locales consultadas</strong>{mensaje.fuentesGuias.map((guia) => {
            const etiqueta = `${guia.titulo} · ${guia.version} · pág. ${guia.pagina}`
            return <article className="med-chat-source" key={guia.fragmento_id}>
              <strong>{etiqueta}</strong>
              {guia.cita && <details className="med-chat-source-excerpt">
                <summary>Cita textual utilizada</summary>
                <blockquote>{guia.cita}</blockquote>
              </details>}
              {guia.fuente_url && <a className="med-chat-source-link" href={guia.fuente_url} target="_blank" rel="noreferrer">
                Abrir fuente original
              </a>}
            </article>
          })}</>}
        </div>}</div></div>)}
    </div>
    {error && <p className="med-chat-error" role="alert">{error}</p>}
    <form className="med-chat-form" onSubmit={enviar}>
      <label className="visually-hidden" htmlFor="med-chat-question">Pregunta sobre las consultas</label>
      <textarea id="med-chat-question" value={pregunta} onChange={(e) => setPregunta(e.target.value)} maxLength={2000} rows={2} placeholder="Escribe tu pregunta sobre el historial…" disabled={cargando} />
      <button type="submit" disabled={cargando || pregunta.trim().length < 2} aria-label="Enviar pregunta">{cargando ? 'Analizando…' : 'Enviar'}</button>
      <small>Respuesta generada localmente; verifica los datos en el registro original.</small>
    </form>
    </section>
  </div>
}
