import { useEffect, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { obtenerEdadOsea, obtenerPlacaEdadOsea, estimarEdadOsea, revisarEdadOsea } from '../api/edadOseaApi.js'
import { validarRevisionEdadOsea } from '../edadOsea.js'
import { ResultadoEdadOsea, HistorialEdadOsea } from './ResultadoEdadOsea.jsx'
import '../pages/edad-osea.css'
import VisorRadiografia from './VisorRadiografia.jsx'
import Boton from '../../../../shared/ui/Boton.jsx'
import { mensajeError } from '../../../../shared/utils/mensajeError.js'
import { formatearFechaHora } from '../../../../shared/utils/formatearFecha.js'
import { useAvisoCambiosSinGuardar } from '../../../../shared/hooks/useAvisoCambiosSinGuardar.js'

function RevisionMedica({ id, analisis, onGuardada, onCancelar, onBloqueo }) {
  const [decision, setDecision] = useState('')
  const [motivo, setMotivo] = useState('')
  const [meses, setMeses] = useState('')
  const [version] = useState(analisis.version_revision)
  const errorValidacion = validarRevisionEdadOsea(decision, motivo, meses)
  const guardar = useMutation({ mutationFn: () => revisarEdadOsea(id, analisis.id, {
    version, decision, motivo: motivo.trim(), edad_corregida_meses: decision === 'corregida' ? Number(meses) : null,
  }), onSuccess: onGuardada })
  const hayCambios = Boolean(decision || motivo || meses) && !guardar.isSuccess
  useAvisoCambiosSinGuardar(hayCambios, true)
  useEffect(() => {
    onBloqueo(hayCambios || guardar.isPending)
    return () => onBloqueo(false)
  }, [hayCambios, guardar.isPending, onBloqueo])
  return <section className="eo-card eo-revision" aria-label="Tu revisión médica">
    <h3>Tu revisión médica</h3>
    <p className="eo-contexto">Decide cómo utilizar esta estimación.</p>
    <div className="rx-ia-campo"><label htmlFor="eo-valoracion">Valoración</label><select id="eo-valoracion" value={decision} disabled={guardar.isPending} onChange={e => setDecision(e.target.value)}>
      <option value="">Selecciona una opción</option>
      <option value="aceptada_como_propuesta">Aceptar como apoyo</option>
      <option value="corregida">Corregir la edad estimada</option>
      <option value="rechazada">Descartar la estimación</option>
    </select></div>
    {decision === 'corregida' && <label className="rx-ia-campo">Tu estimación de edad ósea (meses)<input type="number" min="0" max="239" step="1" value={meses} disabled={guardar.isPending} onChange={e => setMeses(e.target.value)} /></label>}
    <label className="rx-ia-campo">{decision === 'corregida' || decision === 'rechazada' ? 'Motivo de tu valoración' : 'Observaciones (opcional)'}<textarea rows="3" maxLength="2000" value={motivo} disabled={guardar.isPending} onChange={e => setMotivo(e.target.value)} /></label>
    {guardar.error && <p role="alert">{mensajeError(guardar.error)}</p>}
    {guardar.error?.response?.status === 409 && <p>Tu texto se conserva. Recarga el estudio para consultar la revisión vigente antes de intentarlo nuevamente.</p>}
    <div className="eo-acciones"><Boton disabled={Boolean(errorValidacion) || guardar.isPending || !analisis.vigente} title={errorValidacion || undefined} onClick={() => guardar.mutate()}>{guardar.isPending ? 'Guardando…' : 'Guardar revisión médica'}</Boton>
    <Boton variante="secundario" disabled={guardar.isPending} onClick={() => { if (!hayCambios || window.confirm('¿Descartar los cambios de esta revisión?')) onCancelar() }}>Revisar más tarde</Boton></div>
    <p className="eo-contexto">Tu revisión se guarda sin modificar el informe de Rayos X.</p>
  </section>
}

function PlacaYEstimacion({ id, usuarioId, detalle, imagen, alCambiar }) {
  const cache = useQueryClient()
  const claveDetalle = ['edad-osea', usuarioId, 'estudio', id]
  const [confirmada, setConfirmada] = useState(false)
  const [clave, setClave] = useState(() => crypto.randomUUID())
  const [url, setUrl] = useState(null)
  const [revisionAbierta, setRevisionAbierta] = useState(() => {
    const inicial = detalle.analisis.find(a => a.archivo_id === imagen.archivo_id)
    return Boolean(inicial?.vigente && !inicial.revisiones.length)
  })
  const [guardada, setGuardada] = useState(false)
  const [revisionBloqueada, setRevisionBloqueada] = useState(false)
  const archivo = useQuery({ queryKey: ['edad-osea', usuarioId, id, 'archivo', imagen.archivo_id],
    queryFn: ({ signal }) => obtenerPlacaEdadOsea(id, imagen.archivo_id, signal), gcTime: 0 })
  useEffect(() => {
    if (!archivo.data) return undefined
    const enlace = URL.createObjectURL(archivo.data)
    setUrl(enlace)
    return () => URL.revokeObjectURL(enlace)
  }, [archivo.data])
  const historial = detalle.analisis.filter(a => a.archivo_id === imagen.archivo_id)
  const analisis = historial[0]
  const estimar = useMutation({ mutationFn: () => estimarEdadOsea(id, { archivo_id: imagen.archivo_id, confirma_placa: true, clave }),
    onSuccess: a => {
      cache.setQueryData(claveDetalle, d => ({ ...d, analisis: [a, ...d.analisis.filter(v => v.id !== a.id)] }))
      setClave(crypto.randomUUID()); setRevisionAbierta(true); setGuardada(false)
    } })
  const guardarRevision = a => {
    cache.setQueryData(claveDetalle, d => ({ ...d, analisis: d.analisis.map(v => v.id === a.id ? a : v) }))
    setRevisionAbierta(false); setGuardada(true)
  }
  const compatible = imagen.proyeccion_codigo === 'PA' && ['image/png', 'image/jpeg'].includes(imagen.mime_type)
  const tieneRevision = Boolean(analisis?.revisiones.length)
  const editando = revisionAbierta
  return <div className="rx-ia-cuerpo">
    <aside className="rx-ia-visor" aria-label="Placa de mano y muñeca">
      <div className="eo-visor-heading"><h3>Radiografía</h3><span>{imagen.proyeccion_codigo || 'Sin proyección'}</span></div>
      {detalle.imagenes.length > 1 ? <label className="rx-ia-campo eo-selector">Seleccionar placa<select value={imagen.archivo_id} disabled={estimar.isPending || revisionBloqueada} onChange={e => alCambiar(Number(e.target.value))}>
        {detalle.imagenes.map(i => <option key={i.archivo_id} value={i.archivo_id}>{i.nombre_original} · {i.proyeccion_codigo || 'Sin proyección'}</option>)}
      </select></label> : <p className="eo-archivo">{imagen.nombre_original}</p>}
      {archivo.isPending && <p role="status">Cargando placa…</p>}
      {archivo.error && <p role="alert">{mensajeError(archivo.error)}</p>}
      {url && ['image/png', 'image/jpeg'].includes(imagen.mime_type) && <VisorRadiografia ayudaPlegable url={url} alt={imagen.nombre_original} mapa={null} onMapa={() => {}} />}
      {!['image/png', 'image/jpeg'].includes(imagen.mime_type) && <p>Para esta herramienta se necesita una placa PNG o JPEG de 8 bits.</p>}
    </aside>
    <div className="rx-ia-flujo">
      <section className="eo-card eo-calcular">
        <h3>Estimar edad ósea con IA</h3>
        {!analisis && <p className="eo-contexto">Confirma la placa para obtener una estimación.</p>}
        {!detalle.ia_habilitada && <p role="status">La IA está deshabilitada en este servidor. Puedes consultar tus resultados y revisiones anteriores.</p>}
        {!compatible && <p>Selecciona una placa PNG o JPEG con proyección PA registrada por Rayos X.</p>}
        <label className="rx-ia-check"><input type="checkbox" checked={confirmada} disabled={estimar.isPending || !compatible || !url || archivo.isError} onChange={e => setConfirmada(e.target.checked)} /> Confirmo que la placa es PA de mano y muñeca izquierdas.</label>
        <Boton disabled={!confirmada || !compatible || !url || archivo.isError || !detalle.ia_habilitada || estimar.isPending || revisionBloqueada} onClick={() => estimar.mutate()}>{estimar.isPending ? 'Estimando…' : analisis ? 'Estimar de nuevo' : 'Estimar edad ósea'}</Boton>
        {revisionBloqueada && <p role="status">Tienes una revisión sin guardar. Guárdala o elige «Revisar más tarde» antes de repetir el cálculo.</p>}
        {estimar.isPending && <p role="status">Procesando la placa en este equipo. La primera estimación puede tardar más.</p>}
        {estimar.error && <p role="alert">{mensajeError(estimar.error)}</p>}
      </section>
      {analisis && <ResultadoEdadOsea analisis={analisis} />}
      {guardada && <p role="status" className="eo-guardada">Revisión médica guardada. Puedes volver a consultarla en este estudio.</p>}
      {analisis?.vigente && editando && <fieldset disabled={estimar.isPending} style={{ border: 0, padding: 0, margin: 0, minWidth: 0 }}><RevisionMedica key={analisis.id} id={id} analisis={analisis} onGuardada={guardarRevision} onCancelar={() => setRevisionAbierta(false)} onBloqueo={setRevisionBloqueada} /></fieldset>}
      {analisis?.vigente && !editando && <Boton variante="secundario" onClick={() => { setRevisionAbierta(true); setGuardada(false) }}>{tieneRevision ? 'Añadir otra revisión' : 'Revisar estimación'}</Boton>}
      {historial.length > 0 && <HistorialEdadOsea historial={historial} />}
      <details className="eo-card eo-informe"><summary>Informe de Rayos X</summary><p className="rx-texto">{detalle.informe_publicado || 'El informe aún no está publicado. La placa ya está disponible porque Rayos X completó la adquisición.'}</p></details>
    </div>
  </div>
}

export default function EdadOseaDetalle({ id, usuario, onVolver }) {
  const [seleccion, setSeleccion] = useState(null)
  const consulta = useQuery({ queryKey: ['edad-osea', usuario.id, 'estudio', id], queryFn: ({ signal }) => obtenerEdadOsea(id, signal), retry: false })
  if (consulta.isPending) return <p role="status">Cargando estudio de edad ósea…</p>
  if (consulta.error) return <section className="rx-ia"><Boton variante="secundario" onClick={onVolver}>Volver a estudios</Boton><p role="alert">{mensajeError(consulta.error)}</p></section>
  const d = consulta.data
  const imagen = d.imagenes.find(i => i.archivo_id === seleccion) || d.imagenes[0]
  return <section className="rx-ia eo-detalle" aria-label="Asistente médico de edad ósea">
    <header className="eo-cabecera">
      <div className="eo-navegacion"><Boton variante="secundario" onClick={onVolver}>← Volver a estudios</Boton><span className="eo-chip">IA experimental</span></div>
      <div className="eo-identidad"><div><h1>Evaluación de edad ósea</h1><h2>{d.paciente.nombre_completo}</h2></div>
        <details className="eo-datos-estudio"><summary>Datos del estudio</summary><dl className="eo-metadatos">
          <div><dt>Referencia</dt><dd>{d.referencia}</dd></div><div><dt>Código del paciente</dt><dd>{d.paciente.codigo_paciente}</dd></div>
          <div><dt>Sexo registrado</dt><dd>{d.paciente.sexo === 'F' ? 'Femenino' : d.paciente.sexo === 'M' ? 'Masculino' : 'Sin registrar'}</dd></div>
          <div><dt>Fecha de adquisición</dt><dd>{d.adquisicion.fecha_hora_adquisicion ? formatearFechaHora(d.adquisicion.fecha_hora_adquisicion) : 'Sin registrar'}</dd></div>
        </dl></details>
      </div>
    </header>
    {imagen ? <PlacaYEstimacion key={`${id}:${imagen.archivo_id}:${imagen.proyeccion_codigo}:${d.paciente.sexo}:${d.paciente.fecha_nacimiento}:${d.adquisicion.fecha_hora_adquisicion}:${d.adquisicion.lateralidad_realizada}`} id={id} usuarioId={usuario.id} detalle={d} imagen={imagen} alCambiar={setSeleccion} />
      : <p>No hay placas activas. Solicita a Rayos X que revise la carga del estudio.</p>}
  </section>
}
