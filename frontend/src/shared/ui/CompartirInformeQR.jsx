import { useEffect, useState } from 'react'
import { createPortal } from 'react-dom'
import QRCode from 'qrcode'
import Boton from './Boton.jsx'
import Dialogo from './Dialogo.jsx'
import './compartir-informe-qr.css'

export default function CompartirInformeQR({ obtenerEnlace, rutaDescarga = '/descarga/informe', destinoImpresion }) {
  const [qr, setQr] = useState('')
  const [cargando, setCargando] = useState(false)
  const [error, setError] = useState('')
  const [abierto, setAbierto] = useState(false)
  const [destino, setDestino] = useState(null)

  useEffect(() => {
    setDestino(qr && destinoImpresion ? document.querySelector(destinoImpresion) : null)
  }, [qr, destinoImpresion])

  async function mostrar() {
    setAbierto(true)
    setCargando(true)
    setError('')
    setQr('')
    try {
      const { token } = await obtenerEnlace()
      const origen = import.meta.env.VITE_PUBLIC_APP_URL || window.location.origin
      const enlace = `${origen.replace(/\/$/, '')}${rutaDescarga}/${encodeURIComponent(token)}`
      setQr(await QRCode.toDataURL(enlace, { errorCorrectionLevel: 'M', margin: 2, width: 280 }))
    } catch {
      setError('No se pudo cargar el QR. Comprueba tu conexion e intentalo de nuevo.')
    } finally {
      setCargando(false)
    }
  }

  return <>
    {qr && destino && createPortal(<div className="informe-qr-impresion">
      <img src={qr} alt="QR permanente del informe" />
    </div>, destino)}
    <Boton className="consulta-qr-trigger" onClick={mostrar} disabled={cargando}>
      {cargando ? 'Cargando QR...' : 'Mostrar QR'}
    </Boton>
    {abierto && <Dialogo eyebrow="INFORME" titulo="Descargar informe" compacto onCerrar={() => setAbierto(false)}>
      <div className="consulta-qr-dialog-content">
        {cargando && <p role="status">Cargando QR permanente...</p>}
        {error && <p role="alert" className="consulta-qr-error">{error}</p>}
        {qr && <div className="consulta-qr-result">
          <img src={qr} alt="Codigo QR permanente para descargar el informe en PDF" />
          <p>Este QR permite descargar unicamente este informe mientras siga guardado en el sistema.</p>
        </div>}
      </div>
    </Dialogo>}
  </>
}
