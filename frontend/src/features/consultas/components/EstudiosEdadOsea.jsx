import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { listarEdadOsea } from '../../rayos_x/asistente/api/edadOseaApi.js'
import Boton, { BotonEnlace } from '../../../shared/ui/Boton.jsx'
import { mensajeError } from '../../../shared/utils/mensajeError.js'

export default function EstudiosEdadOsea({ pacienteId, usuario }) {
  const [pagina, setPagina] = useState(1)
  const consulta = useQuery({ queryKey: ['edad-osea', usuario.id, 'paciente', pacienteId, pagina],
    queryFn: ({ signal }) => listarEdadOsea(pagina, signal, pacienteId), refetchInterval: 15000 })
  return <section className="med-panel" aria-label="Edad ósea del paciente">
    <div className="med-panel-header"><h2>Edad ósea · herramienta del médico</h2></div>
    <p>Disponible cuando Rayos X completa la adquisición. La estimación y tu revisión se guardan separadas del informe.</p>
    {consulta.isPending && <p role="status">Buscando placas disponibles…</p>}
    {consulta.error && <p role="alert">{mensajeError(consulta.error)}</p>}
    {consulta.data && <>
      {!consulta.data.estudios.length && <p>Aún no hay placas de edad ósea disponibles.</p>}
      {consulta.data.estudios.map(e => <div className="med-lab-request-row" key={e.id}><div><strong>{e.referencia}</strong><p>{e.estado === 'publicado' ? 'Informe publicado' : 'Placa disponible · informe pendiente'}</p></div>
        <BotonEnlace variante="secundario" to={`/imagenes/rayos-x?tipo=edad-osea&estudio=${e.id}`}>Abrir edad ósea</BotonEnlace>
      </div>)}
      {(pagina > 1 || consulta.data.estudios.length === 20) && <div className="lab-actions"><Boton variante="secundario" disabled={pagina === 1} onClick={() => setPagina(p => p - 1)}>Anterior</Boton><span>Página {pagina}</span><Boton variante="secundario" disabled={consulta.data.estudios.length < 20} onClick={() => setPagina(p => p + 1)}>Siguiente</Boton></div>}
    </>}
  </section>
}
