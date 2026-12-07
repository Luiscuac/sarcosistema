import api from './httpClient.js'

export const obtenerEnlaceInformePermanente = async (tipo, id) => {
  const ruta = `/informes/${tipo}/${id}/enlace-permanente`
  try {
    return (await api.get(ruta)).data
  } catch (error) {
    if (error.response?.status !== 404) throw error
    return (await api.post(ruta)).data
  }
}

export const obtenerInformePermanente = async token =>
  (await api.get(`/informes/descarga-permanente/${token}`)).data
