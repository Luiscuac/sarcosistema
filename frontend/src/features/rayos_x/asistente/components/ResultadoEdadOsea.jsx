import { edadEnTexto, DECISIONES_EDAD } from '../edadOsea.js'
import { formatearFechaHora } from '../../../../shared/utils/formatearFecha.js'

export function ResultadoEdadOsea({ analisis }) {
  return <section className="eo-card eo-resultado" aria-label="Resultado de edad ósea">
    <div className="eo-card-heading"><h3>{analisis.vigente ? 'Edad ósea estimada' : 'Estimación anterior'}</h3><span className="eo-chip">Propuesta de IA</span></div>
    <dl className="eo-edades">
      <div className="eo-edad-principal"><dt>Según la radiografía</dt><dd>{edadEnTexto(analisis.edad_osea_meses)}</dd></div>
      <div className="eo-edad-cronologica"><dt>Edad del paciente al tomar la placa</dt><dd>{edadEnTexto(analisis.edad_cronologica_meses)}</dd></div>
    </dl>
    <p className="eo-contexto">Interpreta la diferencia junto con tu evaluación del paciente.</p>
    {!analisis.vigente && <p role="alert" className="eo-aviso">La placa o los datos cambiaron. Calcula una nueva estimación antes de revisarla.</p>}
    <details className="eo-detalles"><summary>Detalles de la estimación</summary>
      <dl className="eo-metadatos"><div><dt>Resultado en meses</dt><dd>{analisis.edad_osea_meses} meses</dd></div>
        <div><dt>Calculada el</dt><dd>{formatearFechaHora(analisis.creado_en)}</dd></div><div><dt>Modelo utilizado</dt><dd>{analisis.modelo}</dd></div></dl>
    </details>
  </section>
}

function RevisionGuardada({ revision }) {
  return <article className="eo-historial-revision">
    <strong>{DECISIONES_EDAD[revision.decision]}</strong>
    {revision.edad_corregida_meses != null && <p>Tu estimación: {edadEnTexto(revision.edad_corregida_meses)} ({revision.edad_corregida_meses} meses).</p>}
    {revision.motivo && <p className="rx-texto">{revision.motivo}</p>}
    <p className="eo-fecha">Revisión {revision.version} · {formatearFechaHora(revision.fecha)}</p>
  </article>
}

export function HistorialEdadOsea({ historial }) {
  const ultima = historial[0]?.revisiones[0]
  return <>
    {ultima && <section className="eo-card eo-revision-guardada"><h3>Tu última revisión</h3><RevisionGuardada revision={ultima} /></section>}
    <details className="eo-card eo-historial">
      <summary>Historial de estimaciones <span className="eo-contador">{historial.length}</span></summary>
      <div className="eo-historial-lista">{historial.map(a => <details key={a.id}>
        <summary><span>{edadEnTexto(a.edad_osea_meses)}</span><span className="eo-fecha">{formatearFechaHora(a.creado_en)}</span></summary>
        {!a.vigente && <p className="eo-aviso">Los datos utilizados han cambiado.</p>}
        {!a.revisiones.length && <p>Sin revisión guardada.</p>}
        {a.revisiones.map(r => <RevisionGuardada key={r.version} revision={r} />)}
      </details>)}</div>
    </details>
  </>
}
