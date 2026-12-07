import { Link } from 'react-router-dom'
import { useConsulta } from '../hooks/useConsultas.js'
import { IdentidadPaciente } from './PacienteFicha.jsx'
import { calcularImc, grupos } from '../utils/formulario.js'
import { fecha } from '../utils/paciente.js'
import { formatearFechaHora } from '../../../shared/utils/formatearFecha.js'
import NavegacionPagina from '../../../shared/ui/NavegacionPagina.jsx'
import CompartirInformeConsulta from './CompartirInformeConsulta.jsx'

function DetalleContenido({ consulta }) {
  const imc = calcularImc(consulta.peso_kg ?? '', consulta.talla_cm ?? '')
  return <>
    {consulta.datos_clinicos_incompatibles && <p role="alert" className="med-error">Los datos clínicos históricos tienen un formato no compatible. Se conservó el registro original; solicita revisión antes de interpretarlo.</p>}
    <div className="med-metadata"><span>Atención: <strong>{formatearFechaHora(consulta.fecha_hora_inicio)}</strong></span><span>Médico: <strong>{consulta.medico_nombre}</strong></span><span>Consulta N.º {consulta.id} · {consulta.estado}</span></div>
    <section className="med-panel med-detail">{grupos.map((grupo) => <div className="med-detail-section" key={grupo.titulo}><h2>{grupo.titulo}</h2><dl>{grupo.campos.map(([campo, etiqueta]) => <div key={campo}><dt>{etiqueta.replace(' *', '')}</dt><dd>{consulta[campo] ?? 'No registrado'}</dd></div>)}{grupo.numerico && <div><dt>IMC calculado</dt><dd>{imc ?? 'No registrado'}</dd></div>}</dl></div>)}</section>
  </>
}

export default function ConsultaDetalle({ id }) {
  const consulta = useConsulta(id)
  if (consulta.isPending) return <p role="status">Cargando consulta…</p>
  if (consulta.isError) return <p role="alert">No se pudo recuperar la consulta.</p>
  const ficha = `/consultas/pacientes/${consulta.data.paciente_id}`
  return <><NavegacionPagina volverA={ficha} textoVolver="Volver a la ficha"
    migas={[{ texto: 'Pacientes', ruta: '/consultas' }, { texto: consulta.data.paciente?.nombre_completo || 'Paciente', ruta: ficha }, { texto: 'Detalle de consulta' }]} />
    <div className="med-heading"><div><p className="med-eyebrow">HISTORIA CLÍNICA</p><h1>Detalle de consulta</h1><p>Registro histórico de solo lectura · {fecha(consulta.data.fecha_hora_inicio)}</p></div>{consulta.data.estado === 'cerrada' && <CompartirInformeConsulta consultaId={consulta.data.id} destinoImpresion=".med-heading" />}</div>{consulta.data.paciente && <><IdentidadPaciente paciente={consulta.data.paciente} />{consulta.data.paciente.estado !== 'activo' && <p className="med-hint">El paciente ya no está activo; esta consulta histórica se conserva en modo lectura.</p>}</>}<DetalleContenido consulta={consulta.data} /></>
}
