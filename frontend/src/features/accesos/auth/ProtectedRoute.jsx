import { useEffect, useState } from 'react'
import { Navigate, useLocation } from 'react-router-dom'
import { useAuth } from './AuthContext.jsx'
import { obtenerUsuarioActual } from '../api/accesosApi.js'
import Boton from '../../../shared/ui/Boton.jsx'

const SIN_ROLES_RESTRINGIDOS = []

export default function ProtectedRoute({
  children,
  rolesPermitidos = SIN_ROLES_RESTRINGIDOS,
}) {
  const { token, logout, finSesion } = useAuth()
  const { pathname, search, hash } = useLocation()
  const [estado, setEstado] = useState('comprobando')
  const [usuario, setUsuario] = useState(null)

  useEffect(() => {
    let activo = true
    if (!token) {
      setEstado('sin-sesion')
      return () => { activo = false }
    }
    setEstado('comprobando')
    obtenerUsuarioActual().then((data) => {
      if (activo) {
        setUsuario(data)
        setEstado(rolesPermitidos.length === 0 || rolesPermitidos.includes(data.rol)
          ? 'autorizado' : 'sin-permiso')
      }
    }).catch(() => {
      if (activo) {
        logout()
        setEstado('sin-sesion')
      }
    })
    return () => { activo = false }
  }, [token, logout, rolesPermitidos])

  if (!token || estado === 'sin-sesion') return <Navigate to={finSesion ? '/sesion-cerrada' : '/login'} replace state={finSesion && {
    reingreso: { ...finSesion, ubicacion: { pathname, search, hash } },
  }} />
  if (estado === 'comprobando') return <main className="session-status">Comprobando sesión…</main>
  if (estado === 'sin-permiso') return (
    <main className="session-status">
      <p>Tu cuenta no tiene acceso a este módulo.</p>
      <Boton type="submit" onClick={logout}>Cerrar sesión</Boton>
    </main>
  )
  return children({ usuario, logout })
}
