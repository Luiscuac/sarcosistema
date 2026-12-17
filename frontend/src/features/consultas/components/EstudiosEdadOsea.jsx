import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { listarEdadOsea } from '../../rayos_x/asistente/api/edadOseaApi.js'
import Boton, { BotonEnlace } from '../../../shared/ui/Boton.jsx'
import { mensajeError } from '../../../shared/utils/mensajeError.js'

export default function EstudiosEdadOsea({ pacienteId, usuario }) {
  const [pagina, setPagina] = useState(1)
  const consulta = useQuery({ queryKey: ['edad-osea', usuario.id, 'paciente', pacienteId, pagina],
    queryFn: ({ signal }) => listarEdadOsea(pagina, signal, pacienteId), refetchInterval: 15000 })
  if (!consulta.data) return consulta.error
    ? <p className="med-message" role="alert">{mensajeError(consulta.error)}</p>
    : null
  if (!consulta.data.estudios.length) return null

  return <section className="med-panel" aria-label="Estudios de edad ósea">
    <div className="med-panel-header"><h2>Estudios de edad ósea</h2><span>Herramienta de apoyo al médico</span></div>
    {consulta.data.estudios.map(e => <div className="med-lab-request-row" key={e.id}><div><strong>{e.referencia}</strong><p>{e.estado === 'publicado' ? 'Informe publicado' : 'Placa disponible · informe pendiente'}</p></div>
      <BotonEnlace variante="secundario" to={`/imagenes/rayos-x?tipo=edad-osea&estudio=${e.id}`}>Abrir edad ósea</BotonEnlace>
    </div>)}
    {(pagina > 1 || consulta.data.estudios.length === 20) && <div className="lab-actions"><Boton variante="secundario" disabled={pagina === 1} onClick={() => setPagina(p => p - 1)}>Anterior</Boton><span>Página {pagina}</span><Boton variante="secundario" disabled={consulta.data.estudios.length < 20} onClick={() => setPagina(p => p + 1)}>Siguiente</Boton></div>}
  </section>
}
