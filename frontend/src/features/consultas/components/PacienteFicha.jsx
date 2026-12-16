import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { useHistorial, usePaginaHistorial, usePaciente } from '../hooks/useConsultas.js'
import { obtenerResultadoPublicadoLaboratorio, obtenerSolicitudesLaboratorio } from '../api/consultasApi.js'
import { edad, fecha } from '../utils/paciente.js'
import SolicitudEcografia from '../../ecografia/components/SolicitudEcografia.jsx'
import SolicitudRayosX from '../../rayos_x/compartido/SolicitudRayosX.jsx'
import ExamenesComplementarios from './ExamenesComplementarios.jsx'
import EstudiosEdadOsea from './EstudiosEdadOsea.jsx'
import RegistrosPublicados from '../../enfermeria/components/RegistrosPublicados.jsx'
import RecetaMedica from './RecetaMedica.jsx'
import DatosRelevantesPaciente from './DatosRelevantesPaciente.jsx'
import { nombreSexo } from '../../../shared/utils/personas.js'
import { formatearFechaHora } from '../../../shared/utils/formatearFecha.js'
import NavegacionPagina from '../../../shared/ui/NavegacionPagina.jsx'

export function IdentidadPaciente({ paciente }) {
  return <div className="med-patient">
    <div><strong>{paciente.nombre_completo}</strong><span>HC {paciente.historia_clinica || 'No registrada'} · {paciente.codigo_paciente}</span></div>
    <dl>
      <div><dt>Documento</dt><dd>{paciente.numero_documento || 'Sin documento'}</dd></div>
      <div><dt>Nacimiento</dt><dd>{fecha(paciente.fecha_nacimiento)}</dd></div>
      <div><dt>Edad</dt><dd>{edad(paciente.fecha_nacimiento)}</dd></div>
      <div><dt>Sexo</dt><dd>{paciente.sexo ? nombreSexo(paciente.sexo) : 'No registrado'}</dd></div>
    </dl>
  </div>
}

function estadoEstudio(estudio) {
  if (estudio.estado === 'publicado') return 'Publicado'
  if (estudio.estado === 'no_realizado') return 'No realizado'
  if (estudio.estado === 'pendiente_muestra') return 'Pendiente de muestra'
  return 'En preparación'
}

function ResultadoPublicadoItem({ estudioId }) {
  const [abierto, setAbierto] = useState(false)
  const resultado = useQuery({
    queryKey: ['consultas', 'laboratorio', 'resultado', estudioId],
    queryFn: () => obtenerResultadoPublicadoLaboratorio(estudioId),
    enabled: abierto,
    retry: false,
  })
  return <details className="med-lab-result-details" onToggle={evento => setAbierto(evento.currentTarget.open)}>
    <summary>Ver resultado publicado</summary>
    {resultado.isPending && <p className="med-message">Cargando resultado…</p>}
    {resultado.isError && <p role="alert" className="med-message">No se pudo cargar el resultado publicado.</p>}
    {resultado.data && <>
      <p className="med-lab-result-meta">Publicado por {resultado.data.responsable_publicacion || 'Laboratorio'} · versión {resultado.data.numero_version}</p>
      <div className="med-table-wrap"><table className="med-table"><thead><tr><th>Parámetro</th><th>Resultado</th><th>Unidad</th><th>Referencia</th></tr></thead>
        <tbody>{resultado.data.parametros.filter(parametro => parametro.valor != null && parametro.valor !== '').map(parametro => <tr key={parametro.id}>
          <td>{parametro.nombre}</td><td>{parametro.valor}</td><td>{parametro.unidad || '—'}</td><td>{parametro.rango_referencia || '—'}</td>
        </tr>)}</tbody></table></div>
      {resultado.data.observaciones && <p className="med-lab-result-observations"><strong>Observaciones:</strong> {resultado.data.observaciones}</p>}
      {!resultado.data.parametros.some(parametro => parametro.valor != null && parametro.valor !== '') && <p className="med-message">El resultado publicado no contiene valores visibles.</p>}
    </>}
  </details>
}

function SolicitudLaboratorioItem({ solicitud, pacienteId }) {
  const finalizada = solicitud.estudios.length > 0
    && solicitud.estudios.every((estudio) => ['publicado', 'no_realizado'].includes(estudio.estado))
  return <div className="med-lab-request">
    <div className="med-lab-request-row">
      <div className="med-lab-request-identity"><strong>{solicitud.referencia}</strong><span>{fecha(solicitud.fecha_solicitud)} · {solicitud.estudios.length} {solicitud.estudios.length === 1 ? 'estudio' : 'estudios'}</span></div>
      <span className={`med-lab-status ${finalizada ? 'med-lab-status-ready' : ''}`}>{finalizada ? 'Finalizada' : 'En proceso'}</span>
      {finalizada
        ? <Link className="med-lab-report-button" to={`/consultas/pacientes/${pacienteId}/laboratorio/${solicitud.id}/informe`}>Ver informe</Link>
        : <button className="med-lab-report-button" type="button" disabled title="Disponible cuando termine el laboratorio">Ver informe</button>}
    </div>
    <details className="med-lab-request-details"><summary>Ver estudios solicitados</summary>
      <ul>{solicitud.estudios.map((estudio) => <li key={estudio.estudio_id}><div><strong>{estudio.tipo_estudio_nombre}</strong><span>{estadoEstudio(estudio)}</span></div>
        {estudio.estado === 'publicado' && <ResultadoPublicadoItem estudioId={estudio.estudio_id} />}
        {estudio.incidencias.map((incidencia, index) => <p key={index}>Constancia: {incidencia.motivo === 'muestra_no_entregada' ? 'Muestra no entregada' : incidencia.motivo === 'toma_rechazada' ? 'Toma rechazada' : 'Toma no realizada'} · {incidencia.descripcion} · {incidencia.responsable} · {formatearFechaHora(incidencia.fecha_hora)}</p>)}</li>)}</ul>
    </details>
  </div>
}

function HistorialConsultas({ historial, pagina, pacienteId }) {
  return <section className="med-panel"><div className="med-panel-header"><h2>Historial de consultas</h2><span>Más recientes primero</span></div>
    {historial.isPending && <p role="status" className="med-message">Cargando historial…</p>}
    {historial.isError && <p role="alert" className="med-message">No se pudo recuperar el historial.</p>}
    {historial.data && (historial.data.items.length ? <div className="med-table-wrap"><table className="med-table"><thead><tr><th>Fecha</th><th>Médico</th><th>Motivo</th><th>Diagnóstico</th><th>Estado</th><th>Acción</th></tr></thead><tbody>{historial.data.items.map(item => <tr key={item.id}><td>{fecha(item.fecha_hora_inicio)}</td><td>{item.medico_nombre}</td><td>{item.motivo_consulta}</td><td>{item.diagnostico_principal || 'No registrado'}</td><td><span className="med-badge">{item.estado}</span></td><td><Link to={`/consultas/${item.id}`}>Ver detalle</Link></td></tr>)}</tbody></table></div> : <p className="med-message">Este paciente no tiene consultas registradas.</p>)}
    {historial.data && <div className="med-pagination"><button disabled={pagina.pagina === 1} onClick={() => pagina.setPagina(x => x - 1)}>Anterior</button><span>Página {pagina.pagina} · {historial.data.total} consultas</span><button disabled={pagina.pagina * historial.data.limite >= historial.data.total} onClick={() => pagina.setPagina(x => x + 1)}>Siguiente</button></div>}
  </section>
}

export default function PacienteFicha({ id, usuario }) {
  const [parametros] = useSearchParams()
  const [seccion, setSeccion] = useState(
    ['relevantes', 'enfermeria', 'receta', 'laboratorio', 'imagenes', 'rayos_x'].includes(parametros.get('seccion'))
      ? parametros.get('seccion')
      : 'consultas',
  )
  const pagina = usePaginaHistorial(id)
  const paciente = usePaciente(id)
  const historial = useHistorial(id, pagina.pagina, seccion === 'consultas' || seccion === 'imagenes' || seccion === 'rayos_x')
  const laboratorio = useQuery({ queryKey: ['consultas', 'laboratorio', id], queryFn: () => obtenerSolicitudesLaboratorio(id), enabled: seccion === 'laboratorio', refetchInterval: 15000 })
  if (paciente.isPending) return <p role="status">Cargando ficha del paciente…</p>
  if (paciente.isError) return <p role="alert">No se pudo cargar el paciente. Comprueba el acceso y vuelve a intentarlo.</p>
  const esDemo = paciente.data.codigo_paciente === 'PAC-DEMO-CONSULTA-001'
  return <>
    <NavegacionPagina volverA="/consultas" textoVolver="Volver a pacientes" migas={[{ texto: 'Pacientes', ruta: '/consultas' }, { texto: paciente.data.nombre_completo }]} />
    <div className="med-heading"><div><p className="med-eyebrow">FICHA CLÍNICA</p><h1>{paciente.data.nombre_completo}</h1></div><div className="med-patient-actions">
      <Link className="med-analysis-button" to={`/consultas/pacientes/${id}/analisis`}>✳ Analizar historial con IA</Link>
      <Link className="primary-button med-button-link" to={`/consultas/pacientes/${id}/nueva`}>+ Nueva consulta</Link>
    </div></div>
    <IdentidadPaciente paciente={paciente.data} />
    <nav className="med-patient-tabs" role="tablist" aria-label="Secciones de la ficha del paciente">
      {[
        ['consultas', 'Consultas'], ['relevantes', 'Datos relevantes'], ['enfermeria', 'Enfermería'], ['receta', 'Receta médica'],
        ['laboratorio', 'Laboratorio'], ['imagenes', 'Ecografías'], ['rayos_x', 'Rayos X'],
      ].map(([key, label]) => <button key={key} type="button" role="tab" aria-selected={seccion === key} className={seccion === key ? 'active' : ''} onClick={() => setSeccion(key)}>{label}</button>)}
    </nav>
    {seccion === 'consultas' && <HistorialConsultas historial={historial} pagina={pagina} pacienteId={id} />}
    {seccion === 'relevantes' && <DatosRelevantesPaciente paciente={paciente.data} />}
    {seccion === 'enfermeria' && <RegistrosPublicados pacienteId={id} />}
    {seccion === 'receta' && <RecetaMedica paciente={paciente.data} />}
    {seccion === 'laboratorio' && <section className="med-panel"><div className="med-panel-header"><h2>Solicitudes de laboratorio</h2></div>
      {laboratorio.isPending && <p className="med-message">Cargando solicitudes de laboratorio…</p>}
      {laboratorio.isError && <p role="alert" className="med-message">No se pudieron cargar las solicitudes de laboratorio.</p>}
      {laboratorio.data?.length === 0 && <p className="med-message">Este paciente no tiene solicitudes de laboratorio.</p>}
      {laboratorio.data?.map(solicitud => <SolicitudLaboratorioItem key={solicitud.id} solicitud={solicitud} pacienteId={id} />)}
    </section>}
    {seccion === 'imagenes' && <div className="med-patient-tab-content">
      <SolicitudEcografia pacienteId={id} usuario={usuario} />
      <ExamenesComplementarios historial={historial} pacienteId={id} modalidad="ecografia" />
    </div>}
    {seccion === 'rayos_x' && <div className="med-patient-tab-content">
      <SolicitudRayosX pacienteId={id} usuario={usuario} />
      <EstudiosEdadOsea key={id} pacienteId={id} usuario={usuario} />
      <ExamenesComplementarios historial={historial} pacienteId={id} modalidad="rayos_x" />
    </div>}
  </>
}
