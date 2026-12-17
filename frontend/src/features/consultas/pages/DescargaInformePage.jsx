import { useEffect, useRef, useState } from 'react'
import { useParams } from 'react-router-dom'
import Boton from '../../../shared/ui/Boton.jsx'
import { obtenerInformePermanente } from '../../../shared/api/informesApi.js'
import { grupos, calcularImc } from '../utils/formulario.js'
import { formatearFecha, formatearFechaHora } from '../../../shared/utils/formatearFecha.js'
import { InformeLaboratorioDocumento } from '../../laboratorio/pages/InformeSolicitudPage.jsx'
import InformeEcografiaDocumento from '../../ecografia/components/InformeEcografiaDocumento.jsx'
import { iniciarDatos } from '../../ecografia/informe.js'
import '../../laboratorio/pages/informe-solicitud.css'
import '../../ecografia/pages/ecografia.css'
import '../../consultas/pages/consultas.css'
import '../components/compartir-informe.css'

function DocumentoConsulta({ informe }) {
  const imc = calcularImc(informe.peso_kg ?? '', informe.talla_cm ?? '')
  return <section className="med-panel med-detail informe-descarga-documento">
    <div className="med-metadata"><span>Atención: <strong>{formatearFechaHora(informe.fecha_hora_inicio)}</strong></span><span>Médico: <strong>{informe.medico_nombre}</strong></span><span>Consulta N.º {informe.id} · {informe.estado}</span></div>
    {grupos.map(grupo => <div className="med-detail-section" key={grupo.titulo}><h2>{grupo.titulo}</h2><dl>{grupo.campos.map(([campo, etiqueta]) => <div key={campo}><dt>{etiqueta.replace(' *', '')}</dt><dd>{informe[campo] ?? 'No registrado'}</dd></div>)}{grupo.numerico && <div><dt>IMC calculado</dt><dd>{imc ?? 'No registrado'}</dd></div>}</dl></div>)}
  </section>
}

function DocumentoReceta({ informe }) {
  return <article className="informe-descarga-documento">
    <header className="med-history-report-header">
      <div><p className="med-eyebrow">INFORME DE RECETA</p><h2>{informe.numero_receta || `Receta #${informe.id}`}</h2><p>Emitida el {formatearFecha(informe.publicado_en || informe.fecha)}</p></div>
    </header>
    <div className="med-history-report">
      <dl className="med-report-meta">
        <div><dt>Paciente</dt><dd>{informe.paciente}</dd></div>
        <div><dt>Historia clínica</dt><dd>{informe.historia_clinica || 'No registrada'}</dd></div>
        <div><dt>Médico prescriptor</dt><dd>{informe.prescriptor || 'No indicado'}</dd></div>
      </dl>
      <section className="med-report-section"><h3>Diagnóstico</h3><p>{informe.diagnostico_principal || 'No indicado'}</p></section>
      <section className="med-report-section"><h3>Medicamentos prescritos <span>{informe.medicamentos?.length || 0}</span></h3>
        <ol className="med-report-medications">{(informe.medicamentos || []).map((medicamento, indice) => <li key={indice}>
          <header><strong>{medicamento.nombre_generico}</strong><span>{medicamento.forma_concentracion}</span></header>
          <p>{medicamento.indicaciones}</p><footer>Cantidad recetada: <strong>{medicamento.cantidad_recetada || 'No especificada'}</strong></footer>
        </li>)}</ol>
      </section>
    </div>
  </article>
}

export default function DescargaInformePage() {
  const { token } = useParams()
  const iniciado = useRef(false)
  const [estado, setEstado] = useState('Preparando la descarga del informe…')
  const [error, setError] = useState(false)
  const [documento, setDocumento] = useState(null)

  useEffect(() => {
    if (iniciado.current) return
    iniciado.current = true
    obtenerInformePermanente(token)
      .then(resultado => {
        setDocumento(resultado)
        setEstado('El informe está listo.')
      })
      .catch(() => {
        setError(true)
        setEstado('Este QR no es válido o el informe ya fue eliminado.')
      })
  }, [token])

  let contenido = null
  if (documento?.tipo === 'laboratorio') contenido = <InformeLaboratorioDocumento informe={documento.informe} />
  if (documento?.tipo === 'ecografia') {
    const estudio = documento.informe
    contenido = <InformeEcografiaDocumento estudio={estudio} datos={iniciarDatos(estudio)}
      guardados={[]} archivos={[]} publicado documentoRef={null} />
  }
  if (documento?.tipo === 'consulta') contenido = <>
    <div className="med-heading informe-descarga-cabecera"><div><p className="med-eyebrow">HISTORIA CLÍNICA</p><h1>Detalle de consulta</h1><p>Registro histórico · {formatearFecha(documento.informe.fecha_hora_inicio)}</p></div></div>
    <dl className="med-patient"><div><dt>Paciente</dt><dd>{documento.informe.paciente?.nombre_completo || 'No registrado'}</dd></div><div><dt>Historia clínica</dt><dd>{documento.informe.paciente?.historia_clinica || 'No registrada'}</dd></div><div><dt>Documento</dt><dd>{documento.informe.paciente?.numero_documento || 'No registrado'}</dd></div></dl>
    <DocumentoConsulta informe={documento.informe} />
  </>
  if (documento?.tipo === 'receta') contenido = <DocumentoReceta informe={documento.informe} />

  return <main className="consulta-descarga-publica">
    <div className="informe-descarga-controles"><h1>Descarga de informe</h1><p role={error ? 'alert' : 'status'}>{estado}</p>
      {documento && <Boton onClick={() => window.print()}>Imprimir o guardar PDF</Boton>}
    </div>
    {contenido}
  </main>
}
