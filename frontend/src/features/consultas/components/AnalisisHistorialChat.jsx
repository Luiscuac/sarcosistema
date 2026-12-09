import { useState } from 'react'
import { analizarHistorialConsultas } from '../api/consultasApi.js'

export default function AnalisisHistorialChat({ pacienteId }) {
  const [pregunta, setPregunta] = useState('')
  const [conversaciones, setConversaciones] = useState([
    { id: 'conversacion-inicial', titulo: 'Nueva conversación', mensajes: [] },
  ])
  const [conversacionActivaId, setConversacionActivaId] = useState('conversacion-inicial')
  const [cargando, setCargando] = useState(false)
  const [error, setError] = useState('')
  const conversacionActiva = conversaciones.find(({ id }) => id === conversacionActivaId)
  const mensajes = conversacionActiva?.mensajes ?? []

  const nuevaConversacion = () => {
    if (cargando) return
    const actual = conversaciones.find(({ id }) => id === conversacionActivaId)
    if (actual && actual.mensajes.length === 0) return
    const id = `conversacion-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`
    setConversaciones((actuales) => [{ id, titulo: 'Nueva conversación', mensajes: [] }, ...actuales])
    setConversacionActivaId(id)
    setPregunta('')
    setError('')
  }

  const enviar = async (evento) => {
    evento.preventDefault()
    const texto = pregunta.trim()
    if (texto.length < 2 || cargando) return
    const idConversacion = conversacionActivaId
    const anteriores = mensajes.slice(-6).map(({ role, content }) => ({ role, content }))
    setPregunta('')
    setError('')
    setCargando(true)
    try {
      const resultado = await analizarHistorialConsultas(pacienteId, texto, anteriores)
      const respuesta = {
        role: 'assistant', content: resultado.respuesta, fuentes: resultado.fuentes,
        consultasAnalizadas: resultado.consultas_analizadas,
        consultasRelevantes: resultado.consultas_relevantes,
        consultasDisponibles: resultado.consultas_disponibles,
        contextoRecortado: resultado.contexto_recortado,
      }
      setConversaciones((actuales) => actuales.map((conversacion) => conversacion.id === idConversacion
        ? { ...conversacion,
          titulo: conversacion.mensajes.length === 0 ? texto.slice(0, 38) : conversacion.titulo,
          mensajes: [...conversacion.mensajes, { role: 'user', content: texto }, respuesta],
        }
        : conversacion))
    } catch {
      setPregunta(texto)
      setError('No se pudo analizar el historial. Comprueba que Ollama esté disponible y vuelve a intentarlo.')
    } finally {
      setCargando(false)
    }
  }
  return <div className="med-chat-workspace">
    <aside className="med-chat-history" aria-label="Historial de conversaciones">
      <div className="med-chat-history-heading"><strong>Conversaciones</strong><small>de esta sesión</small></div>
      <button type="button" className="med-chat-new" onClick={nuevaConversacion} disabled={cargando}>＋ Nueva conversación</button>
      <nav className="med-chat-history-list" aria-label="Seleccionar conversación">
        {conversaciones.map((conversacion) => <button key={conversacion.id} type="button"
          className={conversacion.id === conversacionActivaId ? 'active' : ''}
          aria-current={conversacion.id === conversacionActivaId ? 'page' : undefined}
          disabled={cargando}
          onClick={() => { setConversacionActivaId(conversacion.id); setPregunta(''); setError('') }}>
          <span aria-hidden="true">◷</span>{conversacion.titulo}
        </button>)}
      </nav>
    </aside>
    <section className="med-history-chat" aria-labelledby="history-chat-title">
    <div className="med-chat-heading"><div><p className="med-eyebrow">ASISTENTE LOCAL · QWEN</p><h2 id="history-chat-title">Análisis del historial</h2></div></div>
    <p className="med-chat-scope">Analiza texto de consultas guardadas. Las recetas y los informes de laboratorio e imágenes aún no se incluyen; no se envían imágenes.</p>
    <div className="med-chat-messages" aria-live="polite">
      {mensajes.length === 0 && <div className="med-chat-empty"><span aria-hidden="true">✳</span><p>Explora la evolución clínica con una pregunta</p><small>Por ejemplo: «¿Qué síntomas se repiten en sus consultas?»</small></div>}
      {mensajes.map((mensaje, index) => mensaje.role === 'user'
        ? <div className="med-chat-message med-chat-message-user" key={`${index}-${mensaje.content}`}><span className="med-chat-avatar">M</span><p>{mensaje.content}</p></div>
        : <div className="med-chat-message med-chat-message-assistant" key={`${index}-${mensaje.content}`}><span className="med-chat-avatar" aria-hidden="true">✳</span><div><p>{mensaje.content}</p>{mensaje.fuentes && <div className="med-chat-sources"><strong>Consultas relevantes incluidas: {mensaje.consultasAnalizadas} de {mensaje.consultasRelevantes} · {mensaje.consultasDisponibles} en el historial</strong>
          {mensaje.contextoRecortado && <span>El contexto alcanzó su límite; algunas consultas relevantes quedaron fuera.</span>}
          {mensaje.fuentes.map((fuente) => <span key={fuente.id}>#{fuente.id} · {fuente.fecha ? new Date(fuente.fecha).toLocaleDateString() : 'Fecha sin registrar'}{fuente.motivo ? ` · ${fuente.motivo}` : ''}</span>)}</div>}</div></div>)}
      {cargando && <div className="med-chat-thinking" role="status"><span className="med-chat-avatar" aria-hidden="true">✳</span>Revisando las consultas…</div>}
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
