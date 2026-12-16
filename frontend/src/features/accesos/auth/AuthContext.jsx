import { createContext, useCallback, useContext, useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { actualizarSesion, CLAVE_ACTIVIDAD, datosDelToken } from './sesion.js'
import useInactividad from './useInactividad.js'
import './avisoSesion.css'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const queryClient = useQueryClient()
  const [token, setToken] = useState(() => sessionStorage.getItem('token'))
  const [finSesion, setFinSesion] = useState(null)

  const login = useCallback((accessToken) => {
    actualizarSesion(queryClient, sessionStorage, accessToken)
    sessionStorage.setItem(CLAVE_ACTIVIDAD, String(Date.now()))
    setFinSesion(null)
    setToken(accessToken)
  }, [queryClient])
  const terminar = useCallback((motivo) => {
    const { usuario } = datosDelToken(sessionStorage.getItem('token'))
    actualizarSesion(queryClient, sessionStorage, null)
    sessionStorage.removeItem(CLAVE_ACTIVIDAD)
    setFinSesion(motivo ? { motivo, usuario } : null)
    setToken(null)
  }, [queryClient])
  const logout = useCallback(() => terminar(null), [terminar])
  const segundos = useInactividad(token, terminar)

  return (
    <AuthContext.Provider value={{ token, login, logout, finSesion }}>
      {children}
      {segundos !== null && <aside className="aviso-sesion" aria-label="Aviso de cierre de sesión">
        <strong role="alert">Tu sesión está por cerrarse</strong>
        <p>Interactúa con la página para continuar.</p>
        <span aria-live="off">{segundos} s restantes</span>
      </aside>}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  return useContext(AuthContext)
}
