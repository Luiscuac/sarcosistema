import CompartirInformeQR from '../../../shared/ui/CompartirInformeQR.jsx'
import { obtenerEnlaceInformePermanente } from '../../../shared/api/informesApi.js'

export default function CompartirInformeConsulta({ consultaId, destinoImpresion }) {
  return <CompartirInformeQR
    obtenerEnlace={() => obtenerEnlaceInformePermanente('consulta', consultaId)}
    destinoImpresion={destinoImpresion}
  />
}
