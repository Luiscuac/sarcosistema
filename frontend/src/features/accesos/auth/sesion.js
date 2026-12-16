export function actualizarSesion(queryClient, storage, token) {
  // clear() también destruye/cancela las consultas pendientes: no mezclar sesiones.
  queryClient.clear()
  if (token) storage.setItem('token', token)
  else storage.removeItem('token')
}

export const INACTIVIDAD_MS = 15 * 60 * 1000
export const AVISO_MS = 60 * 1000
export const CLAVE_ACTIVIDAD = 'sarco:ultima-actividad'

export function datosDelToken(token) {
  try {
    const codificado = token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/')
    const { sub, exp } = JSON.parse(globalThis.atob(codificado))
    return { usuario: typeof sub === 'string' ? sub : null, vence: Number.isFinite(exp) ? exp * 1000 : Infinity }
  } catch {
    return { usuario: null, vence: Infinity }
  }
}

export function estadoSesion(ahora, actividad, vencimientoToken) {
  const restante = Math.min(actividad + INACTIVIDAD_MS, vencimientoToken) - ahora
  return {
    motivo: restante <= 0 ? (vencimientoToken <= actividad + INACTIVIDAD_MS ? 'vencida' : 'inactividad') : null,
    segundos: restante > 0 && restante <= AVISO_MS ? Math.ceil(restante / 1000) : null,
  }
}

export function destinoDeReingreso(reingreso, usuarioId) {
  if (reingreso?.usuario !== String(usuarioId)) return null
  const { pathname, search, hash } = reingreso.ubicacion ?? {}
  if (!pathname?.startsWith('/') || pathname.startsWith('//') || pathname.includes('\\') || pathname === '/login') return null
  return { pathname, search, hash }
}
