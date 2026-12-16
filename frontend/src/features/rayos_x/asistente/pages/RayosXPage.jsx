import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import ConsultasLayout from '../../../consultas/components/ConsultasLayout.jsx'
import EstudioDetalle from '../components/EstudioDetalle.jsx'
import EdadOseaDetalle from '../components/EdadOseaDetalle.jsx'
import DesempenoAsistente from '../components/DesempenoAsistente.jsx'
import { listarEstudios } from '../api/rayosXAiApi.js'
import { listarEdadOsea } from '../api/edadOseaApi.js'
import { mensajeErrorAsistente } from '../analisis.js'
import './rayos-x.css'
import Boton from '../../../../shared/ui/Boton.jsx'
import { formatearFechaHora } from '../../../../shared/utils/formatearFecha.js'

export default function RayosXPage({ usuario, logout }) {
  const [pagina, setPagina] = useState(1)
  const [parametros, setParametros] = useSearchParams()
  const [verDesempeno, setVerDesempeno] = useState(false)
  const edadOsea = parametros.get('tipo') === 'edad-osea'
  const seleccion = Number(parametros.get('estudio')) || null
  const consulta = useQuery({ queryKey: ['imagenes', usuario.id, 'estudios', edadOsea ? 'edad-osea' : 'torax', pagina],
    queryFn: ({ signal }) => edadOsea ? listarEdadOsea(pagina, signal) : listarEstudios(pagina, signal) })
  const volver = () => setParametros(edadOsea ? { tipo: 'edad-osea' } : {})
  const abrir = id => { setParametros({ ...(edadOsea ? { tipo: 'edad-osea' } : {}), estudio: id }); window.scrollTo(0, 0) }
  const cambiarTipo = tipo => { setPagina(1); setParametros(tipo === 'edad-osea' ? { tipo } : {}) }
  if (seleccion) return <ConsultasLayout usuario={usuario} logout={logout} area="rayos-x">
    {edadOsea ? <EdadOseaDetalle key={`${usuario.id}:${seleccion}`} id={seleccion} usuario={usuario} onVolver={volver} />
      : <EstudioDetalle key={`${usuario.id}:${seleccion}`} id={seleccion} usuario={usuario} habilitada={consulta.data?.ia_habilitada} onVolver={volver} />}
  </ConsultasLayout>
  return <ConsultasLayout usuario={usuario} logout={logout} area="rayos-x">
      <div className={edadOsea ? 'eo-listado' : undefined}>
        <div className="lab-title-row"><div><p className="lab-eyebrow">HERRAMIENTAS DEL MÉDICO</p><h1>Estudios radiológicos</h1><p className="lab-intro">Consulta las placas y utiliza el asistente correspondiente para apoyar tu evaluación.</p></div>{!edadOsea && <Boton variante="secundario" aria-haspopup="dialog" onClick={() => setVerDesempeno(true)}>Desempeño del asistente de tórax</Boton>}</div>
        <nav className="med-patient-tabs" aria-label="Tipo de asistente radiológico">
          <button type="button" aria-pressed={!edadOsea} className={!edadOsea ? 'active' : ''} onClick={() => cambiarTipo('torax')}>Tórax</button>
          <button type="button" aria-pressed={edadOsea} className={edadOsea ? 'active' : ''} onClick={() => cambiarTipo('edad-osea')}>Edad ósea</button>
        </nav>
        <p>{edadOsea ? 'Selecciona una placa de mano y muñeca para estimar la edad ósea y registrar tu revisión.' : 'Radiografías de tórax con informe publicado. Abre una para analizarla con el asistente.'}</p>
        {verDesempeno && <DesempenoAsistente usuario={usuario} onCerrar={() => setVerDesempeno(false)} />}
        <p className="rx-advertencia">Prototipo universitario. La IA no diagnostica, no publica informes y no sustituye la revisión médica.</p>
        {consulta.isPending && <p role="status">Cargando estudios…</p>}
        {consulta.error && <p role="alert">{mensajeErrorAsistente(consulta.error)}</p>}
        {consulta.data && <>
          {!consulta.data.estudios.length && <p>{edadOsea ? 'Todavía no hay estudios de edad ósea con adquisición completada.' : 'No hay estudios publicados disponibles para tu cuenta.'}</p>}
          <div className="rx-tabla lab-list-panel lab-table-wrap"><table className="lab-table"><thead><tr>{edadOsea ? <><th>Paciente</th><th>Adquisición</th><th>Informe radiológico</th></> : <><th>Referencia</th><th>Paciente</th><th>Estudio</th></>}<th>Acción</th></tr></thead><tbody>
            {consulta.data.estudios.map(e => <tr key={e.id}>{edadOsea ? <><td><strong>{e.paciente}</strong><span className="eo-listado-referencia">{e.referencia}</span></td><td>{e.fecha_hora_adquisicion ? formatearFechaHora(e.fecha_hora_adquisicion) : 'Sin fecha registrada'}</td><td>{e.estado === 'publicado' ? 'Publicado' : 'Pendiente'}</td></> : <><td>{e.referencia}</td><td>{e.paciente}<br /><small>{e.codigo_paciente}</small></td><td>{e.estudio}</td></>}<td><Boton variante="secundario" onClick={() => abrir(e.id)}>{edadOsea ? 'Ver placa' : 'Abrir'}</Boton></td></tr>)}
          </tbody></table></div>
          <div className="lab-actions"><Boton variante="secundario" disabled={pagina === 1} onClick={() => setPagina(p => p - 1)}>Anterior</Boton><span>Página {pagina}</span><Boton variante="secundario" disabled={consulta.data.estudios.length < 20} onClick={() => setPagina(p => p + 1)}>Siguiente</Boton></div>
        </>}
      </div>
  </ConsultasLayout>
}
