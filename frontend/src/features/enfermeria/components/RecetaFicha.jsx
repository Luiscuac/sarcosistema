import { formatearFecha, formatearFechaHora } from '../../../shared/utils/formatearFecha.js'
import CompartirInformeQR from '../../../shared/ui/CompartirInformeQR.jsx'
import { obtenerEnlaceInformePermanente } from '../../../shared/api/informesApi.js'
import '../pages/enfermeria.css'

export default function RecetaFicha({ receta, paciente, estado = 'Emitida' }) {
  const fechaEmision = receta.publicado_en
    ? formatearFechaHora(receta.publicado_en)
    : formatearFecha(receta.fecha)
  const prescriptor = receta.prescriptor || receta.registrado_por || 'No indicado'
  return <article className="enf-panel enf-prescription-card">
    <header id={`receta-header-${receta.id}`} className="enf-prescription-heading">
      <div><span className="enf-prescription-kicker">RECETA MÉDICA</span><h2>{receta.numero_receta || `Receta #${receta.id}`}</h2></div>
      <div className="enf-prescription-actions"><span className="enf-prescription-status">{estado}</span>
        <CompartirInformeQR obtenerEnlace={() => obtenerEnlaceInformePermanente('receta', receta.id)} destinoImpresion={`#receta-header-${receta.id}`} />
      </div>
    </header>
    <dl className="enf-prescription-meta">
      {paciente && <div><dt>Paciente</dt><dd>{paciente}</dd></div>}
      <div><dt>Historia clínica</dt><dd>{receta.historia_clinica || 'No registrada'}</dd></div>
      <div><dt>Médico prescriptor</dt><dd>{prescriptor}</dd></div>
      <div><dt>Fecha de emisión</dt><dd>{fechaEmision}</dd></div>
    </dl>
    <div className="enf-prescription-diagnosis"><span>Diagnóstico</span><p>{receta.diagnostico_principal || 'No indicado'}</p></div>
    <div className="enf-prescription-meds">
      <h3>Medicamentos prescritos <span>{receta.medicamentos?.length || 0}</span></h3>
      {receta.medicamentos?.length
        ? receta.medicamentos.map((medicamento, indice) => <section className="enf-prescription-med" key={`${receta.id}-${indice}`}>
          <div><strong>{medicamento.nombre_generico}</strong><span>{medicamento.forma_concentracion}</span></div>
          <p>{medicamento.indicaciones}</p>
          <footer><span>Cantidad prescrita</span><strong>{medicamento.cantidad_recetada || 'No especificada'}</strong></footer>
        </section>)
        : <p className="enf-message">La receta no tiene medicamentos registrados.</p>}
    </div>
  </article>
}
