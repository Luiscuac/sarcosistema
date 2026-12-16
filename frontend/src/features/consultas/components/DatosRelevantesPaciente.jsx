import { useEffect, useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { actualizarDatosRelevantes } from '../api/consultasApi.js'
import AlergiasMedicamentos from './AlergiasMedicamentos.jsx'
import Boton from '../../../shared/ui/Boton.jsx'
import { listasDesdeTexto, valoresTexto } from '../utils/datosRelevantes.js'

const campos = [
  ['enfermedades_cronicas', 'Enfermedades crónicas', 'Registra diagnóstico, tratamiento o seguimiento.', 'Ej.: diabetes, hipertensión, asma'],
  ['condiciones_cardiacas', 'Problemas del corazón', 'Incluye alteraciones crónicas o antecedentes relevantes.', 'Ej.: insuficiencia cardíaca, arritmia'],
  ['cirugias', 'Cirugías relevantes', 'Incluye procedimiento y año aproximado si se conoce.', 'Ej.: colecistectomía el 2024'],
  ['organos_faltantes', 'Órgano o parte ausente', 'Describe amputaciones o órganos extirpados.', 'Ej.: riñón izquierdo extirpado'],
  ['medicamentos_permanentes', 'Medicamentos permanentes', 'Anota nombre, dosis o frecuencia conocida.', 'Ej.: losartán 50 mg'],
]

export default function DatosRelevantesPaciente({ paciente }) {
  const cache = useQueryClient()
  const datos = paciente.datos_relevantes_medico || {}
  const [formulario, setFormulario] = useState(valoresTexto(datos))
  const [errorValidacion, setErrorValidacion] = useState('')

  useEffect(() => {
    setFormulario(valoresTexto(paciente.datos_relevantes_medico || {}))
  }, [paciente.id, paciente.datos_relevantes_medico])

  const guardar = useMutation({
    mutationFn: nuevo => actualizarDatosRelevantes(paciente.id, nuevo),
    onSuccess: actualizado => {
      const clave = ['consultas', 'paciente']
      cache.setQueriesData(
        { queryKey: clave, predicate: ({ queryKey }) =>
          queryKey.length === 3 && String(queryKey[2]) === String(paciente.id) },
        actual => actual && { ...actual, datos_relevantes_medico: actualizado },
      )
      setErrorValidacion('')
    },
  })

  const cambiar = (campo, valor) => {
    setFormulario(actual => ({ ...actual, [campo]: valor }))
    guardar.reset()
  }

  const enviar = evento => {
    evento.preventDefault()
    const nuevo = {
      enfermedades_cronicas: listasDesdeTexto(formulario.enfermedades_cronicas),
      condiciones_cardiacas: listasDesdeTexto(formulario.condiciones_cardiacas),
      cirugias: listasDesdeTexto(formulario.cirugias),
      organos_faltantes: listasDesdeTexto(formulario.organos_faltantes),
      medicamentos_permanentes: listasDesdeTexto(formulario.medicamentos_permanentes),
      otros: formulario.otros.trim() || null,
    }
    const demasiados = Object.entries(nuevo).some(([campo, valor]) => {
      if (campo === 'otros') return false
      return valor.length > 100
    })
    if (demasiados || nuevo.otros?.length > 5000) {
      setErrorValidacion('Revisa los límites: máximo 100 datos por categoría y 5000 caracteres adicionales.')
      return
    }
    setErrorValidacion('')
    guardar.mutate(nuevo)
  }

  return <div className="med-relevant-data">
    <header className="med-relevant-heading">
      <div>
        <p className="med-eyebrow">RESUMEN CLÍNICO</p>
        <h2>Datos relevantes para el médico</h2>
        <p>Consulta rápida de antecedentes generales y riesgos que deberían considerarse en la atención.</p>
      </div>
      <span className="med-relevant-heading-mark" aria-hidden="true">+</span>
    </header>
    <AlergiasMedicamentos paciente={paciente} />
    <section className="med-relevant-form" aria-label="Datos relevantes para el médico">
      <form onSubmit={enviar}>
        <div className="med-relevant-grid">
          {campos.map(([clave, etiqueta, descripcion, ayuda]) => <article className="med-relevant-card" key={clave}>
            <label>
              <span className="med-relevant-card-title">{etiqueta}</span>
              <span className="med-relevant-card-description">{descripcion}</span>
              <textarea
                rows={4}
                value={formulario[clave]}
                placeholder={ayuda}
                disabled={guardar.isPending}
                onChange={evento => cambiar(clave, evento.target.value)}
              />
              <span className="med-relevant-card-hint">Un dato por línea</span>
            </label>
          </article>)}
          <article className="med-relevant-card med-relevant-wide">
            <label>
              <span className="med-relevant-card-title">Otros datos clínicos importantes</span>
              <span className="med-relevant-card-description">Cuidados especiales, limitaciones o antecedentes no incluidos arriba.</span>
              <textarea
                rows={5}
                maxLength={5000}
                value={formulario.otros}
                placeholder="Ej.: discapacidad, aislamiento necesario, cuidados especiales"
                disabled={guardar.isPending}
                onChange={evento => cambiar('otros', evento.target.value)}
              />
              <span className="med-relevant-card-hint">{formulario.otros.length}/5000 caracteres</span>
            </label>
          </article>
        </div>
        {errorValidacion && <p role="alert" className="med-error">{errorValidacion}</p>}
        {guardar.isError && <p role="alert" className="med-error">No se pudieron guardar los datos relevantes.</p>}
        {guardar.isSuccess && <p role="status" className="med-relevant-saved">Datos relevantes guardados.</p>}
        <div className="med-form-actions">
          <Boton type="button" variante="secundario" disabled={guardar.isPending}
            onClick={() => setFormulario(valoresTexto(paciente.datos_relevantes_medico || {}))}>
            Deshacer cambios
          </Boton>
          <Boton type="submit" disabled={guardar.isPending}>Guardar datos relevantes</Boton>
        </div>
      </form>
    </section>
  </div>
}
