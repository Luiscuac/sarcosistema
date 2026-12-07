import { useEffect, useRef, useState } from 'react'
import { useParams } from 'react-router-dom'
import { jsPDF } from 'jspdf'
import QRCode from 'qrcode'
import Boton from '../../../shared/ui/Boton.jsx'
import { obtenerInformePermanente } from '../../../shared/api/informesApi.js'
import { grupos } from '../utils/formulario.js'
import '../components/compartir-informe.css'

function crearPdf(tipo, informe, qrImagen) {
  const pdf = new jsPDF({ unit: 'mm', format: 'a4' })
  const margen = 18
  let ancho = 140
  let y = 20
  const asegurarEspacio = alto => {
    if (y + alto > 278) { pdf.addPage(); y = 20 }
  }
  const escribir = (texto, { tamano = 10, negrita = false, espacio = 1.5 } = {}) => {
    pdf.setFont('helvetica', negrita ? 'bold' : 'normal')
    pdf.setFontSize(tamano)
    const lineas = pdf.splitTextToSize(String(texto ?? ''), ancho)
    asegurarEspacio(lineas.length * 5 + espacio)
    pdf.text(lineas, margen, y)
    y += lineas.length * 5 + espacio
  }
  const titulo = { laboratorio: 'INFORME DE LABORATORIO', ecografia: 'INFORME DE ECOGRAFÍA', receta: 'RECETA MÉDICA' }[tipo]
    || 'INFORME DE CONSULTA MÉDICA'
  escribir('CENTRO DE SALUD INTEGRAL SARCOBAMBA', { tamano: 12, negrita: true, espacio: 2 })
  escribir(titulo, { tamano: 15, negrita: true, espacio: 4 })
  pdf.addImage(qrImagen, 'PNG', 166, 10, 26, 26)
  y = Math.max(y, 45)
  ancho = 174

  if (tipo === 'consulta') {
    escribir(`Consulta N.º ${informe.id} · ${informe.estado}`, { negrita: true })
    escribir(`Fecha: ${informe.fecha_hora_inicio || 'No registrada'}`)
    escribir(`Paciente: ${informe.paciente?.nombre_completo || 'No registrado'}`)
    escribir(`Historia clínica: ${informe.paciente?.historia_clinica || 'No registrada'}`)
    escribir(`Documento: ${informe.paciente?.numero_documento || 'No registrado'}`)
    escribir(`Médico: ${informe.medico_nombre || 'No registrado'}`, { espacio: 4 })
    for (const grupo of grupos) {
      escribir(grupo.titulo, { tamano: 12, negrita: true, espacio: 2 })
      for (const [campo, etiqueta] of grupo.campos) {
        escribir(`${etiqueta.replace(' *', '')}: ${informe[campo] ?? 'No registrado'}`)
      }
      if (grupo.numerico) {
        const peso = Number(informe.peso_kg)
        const talla = Number(informe.talla_cm) / 100
        const imc = peso > 0 && talla > 0 ? Math.round(peso / (talla * talla) * 10) / 10 : null
        escribir(`IMC calculado: ${imc ?? 'No registrado'}`, { espacio: 4 })
      }
    }
  } else if (tipo === 'laboratorio') {
    escribir(`Referencia: ${informe.referencia}`)
    escribir(`Paciente: ${informe.paciente_nombre}`)
    escribir(`Documento: ${informe.paciente_documento || 'No registrado'}`)
    escribir(`Fecha de solicitud: ${informe.fecha_solicitud}`)
    escribir(`Médico solicitante: ${informe.medico_solicitante_nombre || 'No registrado'}`, { espacio: 4 })
    for (const resultado of informe.resultados || []) {
      escribir(`${resultado.nombre} · ${resultado.referencia}`, { tamano: 12, negrita: true, espacio: 2 })
      for (const parametro of resultado.parametros || []) {
        const referencia = parametro.rango_referencia ? ` · Referencia: ${parametro.rango_referencia}` : ''
        escribir(`${parametro.nombre}: ${parametro.valor}${parametro.unidad ? ` ${parametro.unidad}` : ''}${referencia}`)
      }
      if (resultado.observaciones) escribir(`Observaciones: ${resultado.observaciones}`)
      escribir(`Autorizó: ${resultado.responsable_publicacion || 'No registrado'}`, { espacio: 3 })
    }
    for (const estudio of informe.estudios_no_realizados || []) {
      escribir(`${estudio.nombre}: no realizado (${estudio.motivo})`)
      if (estudio.descripcion) escribir(estudio.descripcion)
    }
  } else if (tipo === 'ecografia') {
    escribir(`Paciente: ${informe.paciente_nombre}`)
    escribir(`Historia clínica: ${informe.historia_clinica || 'No registrada'}`)
    escribir(`Estudio: ${informe.tipo_estudio_nombre}`)
    escribir(`Referencia: ${informe.referencia}`)
    escribir(`Fecha: ${informe.fecha_solicitud || informe.informe.fecha_hora_publicacion}`, { espacio: 4 })
    const datos = informe.informe.datos_ecografia
    if (datos) {
      if (datos.zona) escribir(`Zona estudiada: ${datos.zona}`)
      for (const [organo, texto] of Object.entries(datos.evaluaciones || {})) escribir(`${organo}: ${texto}`)
      if (datos.observaciones) escribir(`Observaciones: ${datos.observaciones}`)
      escribir('CONCLUSIÓN', { tamano: 12, negrita: true, espacio: 2 })
      escribir(datos.conclusion || 'No registrada.')
    } else {
      escribir(informe.informe.descripcion_texto || 'El informe no tiene texto registrado.')
    }
    escribir(`Médico solicitante: ${informe.medico_solicitante || 'No registrado'}`, { espacio: 4 })
  } else {
    escribir(`Receta: ${informe.numero_receta || `#${informe.id}`}`)
    escribir(`Paciente: ${informe.paciente}`)
    escribir(`Historia clínica: ${informe.historia_clinica || 'No registrada'}`)
    escribir(`Fecha: ${informe.publicado_en || informe.fecha}`)
    escribir(`Médico prescriptor: ${informe.prescriptor || 'No indicado'}`)
    escribir(`Diagnóstico: ${informe.diagnostico_principal || 'No indicado'}`, { espacio: 4 })
    escribir('Medicamentos prescritos', { tamano: 12, negrita: true, espacio: 2 })
    for (const medicamento of informe.medicamentos || []) {
      escribir(`${medicamento.nombre_generico} · ${medicamento.forma_concentracion}`, { negrita: true })
      escribir(medicamento.indicaciones || 'Sin indicaciones')
      escribir(`Cantidad: ${medicamento.cantidad_recetada || 'No especificada'}`, { espacio: 3 })
    }
  }

  const nombre = tipo === 'receta' ? `receta-${informe.id}` : `${tipo}-${informe.referencia || informe.id}`
  pdf.save(`${nombre.replace(/[^\w.-]+/g, '_')}.pdf`)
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
      .then(async resultado => {
        setDocumento(resultado)
        const qr = await QRCode.toDataURL(window.location.href, { errorCorrectionLevel: 'M', margin: 1, width: 240 })
        crearPdf(resultado.tipo, resultado.informe, qr)
        setEstado('El informe está listo. Si la descarga no comenzó automáticamente, pulsa el botón.')
      })
      .catch(() => {
        setError(true)
        setEstado('Este QR no es válido o el informe ya fue eliminado.')
      })
  }, [token])

  return <main className="consulta-descarga-publica">
    <section><h1>Descarga de informe</h1><p role={error ? 'alert' : 'status'}>{estado}</p>
      {documento && <Boton onClick={async () => {
        const qr = await QRCode.toDataURL(window.location.href, { errorCorrectionLevel: 'M', margin: 1, width: 240 })
        crearPdf(documento.tipo, documento.informe, qr)
      }}>Descargar PDF</Boton>}
    </section>
  </main>
}
