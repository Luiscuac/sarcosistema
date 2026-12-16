import { useEffect, useState } from 'react'
import Dialogo from '../../../../shared/ui/Dialogo.jsx'
import VisorRadiografia from '../../asistente/components/VisorRadiografia.jsx'
import { obtenerVistaImagen } from '../../compartido/api/radiologiaApi.js'
import { tamanoLegible } from '../utils/informe.js'
import Boton from '../../../../shared/ui/Boton.jsx'
import { formatearFechaHora } from '../../../../shared/utils/formatearFecha.js'

// Devuelve la URL de la vista, null mientras carga y false si falló la carga.
export function useVistaImagen(archivoId) {
  const [vista, setVista] = useState(null)
  useEffect(() => {
    if (!archivoId) return undefined
    let vigente = true
    let creada
    obtenerVistaImagen(archivoId).then(blob => {
      creada = URL.createObjectURL(blob)
      if (vigente) setVista({ archivoId, url: creada })
      else URL.revokeObjectURL(creada)
    }).catch(() => { if (vigente) setVista({ archivoId, url: false }) })
    return () => { vigente = false; if (creada) URL.revokeObjectURL(creada) }
  }, [archivoId])
  return vista?.archivoId === archivoId ? vista?.url ?? null : null
}

function Miniatura({ imagen, proyecciones, editable, ocupado, onAsignar, onRetirar, onAbrir }) {
  const url = useVistaImagen(imagen.archivo_id)
  return <article className="rxe-miniatura">
    <button type="button" className="rxe-miniatura-imagen" onClick={() => onAbrir(imagen)} disabled={!url}>
      {url ? <img src={url} alt={`Vista de ${imagen.nombre_original}`} /> : <span role={url === false ? 'alert' : undefined}>{url === false ? 'No se pudo cargar la vista.' : 'Cargando vista…'}</span>}
    </button>
    <div><strong>{imagen.nombre_original}</strong><small>{tamanoLegible(imagen.tamano_bytes)} · {formatearFechaHora(imagen.fecha_carga)}</small></div>
    <label>Proyección<select value={imagen.proyeccion_codigo || ''} disabled={!editable || ocupado} onChange={e => onAsignar(imagen.id, e.target.value || null)}>
      <option value="">Sin asignar</option>{proyecciones.map(p => <option key={p.codigo} value={p.codigo}>{p.nombre}</option>)}
    </select></label>
    {editable && <Boton variante="secundario" onClick={() => onRetirar(imagen)}>Retirar</Boton>}
  </article>
}

function VisorDialogo({ imagen, onCerrar }) {
  const url = useVistaImagen(imagen.archivo_id)
  return <Dialogo titulo={imagen.nombre_original} onCerrar={onCerrar}>
    <div className="lab-dialog-body rxe-visor-dialogo">{url ? <VisorRadiografia url={url} alt={imagen.nombre_original} vision={undefined} mapa={null} onMapa={() => {}} /> : <p role={url === false ? 'alert' : undefined}>{url === false ? 'No se pudo cargar la imagen.' : 'Cargando imagen…'}</p>}</div>
  </Dialogo>
}

export default function GaleriaImagenes({ imagenes, proyecciones, editable, ocupado, onAsignar, onRetirar }) {
  const [visor, setVisor] = useState(null)
  const [retirar, setRetirar] = useState(null)
  const [motivo, setMotivo] = useState('')
  return <>
    <div className="rxe-galeria">{imagenes.length ? imagenes.map(imagen => <Miniatura key={imagen.id} imagen={imagen} proyecciones={proyecciones}
      editable={editable} ocupado={ocupado} onAsignar={onAsignar} onRetirar={setRetirar} onAbrir={setVisor} />) : <p>No hay imágenes adjuntas.</p>}</div>
    {visor && <VisorDialogo imagen={visor} onCerrar={() => setVisor(null)} />}
    {retirar && <Dialogo compacto eyebrow="CONFIRMAR" titulo="Retirar imagen" bloqueado={ocupado} onCerrar={() => { setRetirar(null); setMotivo('') }}>
      <div className="lab-dialog-body lab-confirm-body"><p>La imagen quedará retirada con trazabilidad; el archivo no se borrará.</p>
        <label className="lab-search-label">Motivo *<textarea required value={motivo} onChange={e => setMotivo(e.target.value)} /></label>
        {!motivo.trim() && <p className="lab-form-hint">Escribe el motivo para continuar.</p>}</div>
      <footer className="lab-dialog-footer"><Boton variante="secundario" disabled={ocupado} onClick={() => { setRetirar(null); setMotivo('') }}>Volver</Boton><button type="button" className="lab-incidence-submit" disabled={ocupado || !motivo.trim()} onClick={() => onRetirar(retirar.id, motivo, () => { setRetirar(null); setMotivo('') })}>{ocupado ? 'Procesando...' : 'Retirar imagen'}</button></footer>
    </Dialogo>}
  </>
}
