import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { actualizarAlergias } from '../api/consultasApi.js'
import Boton from '../../../shared/ui/Boton.jsx'

export default function AlergiasMedicamentos({ paciente }) {
  const cache = useQueryClient()
  const alergias = paciente.alergias_medicamentos
  const [estado, setEstado] = useState(null)
  const [texto, setTexto] = useState('')
  const guardar = useMutation({
    mutationFn: medicamentos => actualizarAlergias(paciente.id, medicamentos),
    onSuccess: ({ medicamentos }) => {
      const clave = ['consultas', 'paciente']
      const coincide = ({ queryKey }) => queryKey.length === 3 && String(queryKey[2]) === String(paciente.id)
      cache.setQueriesData({ queryKey: clave, predicate: coincide }, actual =>
        actual && { ...actual, alergias_medicamentos: medicamentos })
      setEstado(null)
      void cache.invalidateQueries({ queryKey: clave, predicate: coincide })
    },
  })
  function editar() {
    guardar.reset()
    setEstado(alergias == null ? 'desconocido' : alergias.length ? 'registradas' : 'ninguna')
    setTexto(alergias?.join('\n') ?? '')
  }
  function enviar(evento) {
    evento.preventDefault()
    const nombres = texto.split('\n').map(nombre => nombre.trim()).filter(Boolean)
    if (estado === 'registradas' && (!nombres.length || nombres.length > 50 || nombres.some(n => n.length > 300))) return
    guardar.mutate(estado === 'desconocido' ? null : estado === 'ninguna' ? [] : nombres)
  }
  const nombresValidos = texto.trim() && texto.split('\n').filter(linea => linea.trim()).length <= 50
    && texto.split('\n').every(nombre => nombre.trim().length <= 300)
  return <section className="med-relevant-card med-relevant-allergy" aria-label="Alergias a medicamentos">
    <div className="med-relevant-card-heading">
      <div className="med-relevant-card-icon" aria-hidden="true">A</div>
      <div>
        <h3>Alergias a medicamentos</h3>
        <p>Información crítica para nuevas recetas</p>
      </div>
      {alergias?.length
        ? <span className="med-relevant-status med-relevant-status--alert">{alergias.length} registrada{alergias.length === 1 ? '' : 's'}</span>
        : <span className="med-relevant-status">{alergias == null ? 'Sin información' : 'Sin alergias conocidas'}</span>}
    </div>
    {alergias?.length ? <p className="med-relevant-allergy-list">{alergias.join(' · ')}</p>
      : <p className="med-relevant-empty">{alergias == null ? 'Todavía no se registró esta información.' : 'No existen alergias a medicamentos conocidas.'}</p>}
    {estado === null ? <Boton type="button" variante="secundario" onClick={editar}>Actualizar alergias</Boton>
      : <form onSubmit={enviar}>
        <div className="med-fields med-fields--single">
          <label>Estado de alergias
            <select className="med-allergy-select" value={estado} disabled={guardar.isPending} onChange={e => setEstado(e.target.value)}>
              <option value="desconocido">Sin información</option>
              <option value="ninguna">Sin alergias conocidas</option>
              <option value="registradas">Alergias registradas</option>
            </select>
          </label>
          {estado === 'registradas' && <label>Nombres genéricos, uno por línea
            <textarea value={texto} rows={3} required disabled={guardar.isPending} onChange={e => setTexto(e.target.value)} />
            <span className="med-hint">Hasta 50 nombres, de hasta 300 caracteres cada uno.</span>
          </label>}
        </div>
        {guardar.isError && <p role="alert" className="med-error">No se pudieron actualizar las alergias.</p>}
        <div className="med-form-actions">
          <Boton type="button" variante="secundario" disabled={guardar.isPending} onClick={() => setEstado(null)}>Cancelar</Boton>
          <Boton type="submit" disabled={guardar.isPending || (estado === 'registradas' && !nombresValidos)}>Guardar alergias</Boton>
        </div>
      </form>}
  </section>
}
