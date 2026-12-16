import api from '../../../../shared/api/httpClient.js'

const base = '/imagenes/edad-osea/estudios'
export const listarEdadOsea = async (pagina, signal, pacienteId) =>
  (await api.get(base, { params: { pagina, paciente_id: pacienteId }, signal })).data
export const obtenerEdadOsea = async (id, signal) => (await api.get(`${base}/${id}`, { signal })).data
export const obtenerPlacaEdadOsea = async (id, archivoId, signal) =>
  (await api.get(`${base}/${id}/archivos/${archivoId}`, { responseType: 'blob', signal })).data
export const estimarEdadOsea = async (id, datos) =>
  (await api.post(`${base}/${id}/estimaciones`, datos, { timeout: 90000 })).data
export const revisarEdadOsea = async (id, analisisId, datos) =>
  (await api.post(`${base}/${id}/estimaciones/${analisisId}/revision`, datos)).data
