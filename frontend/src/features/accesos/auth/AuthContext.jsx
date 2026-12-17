import { createContext, useCallback, useContext, useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { actualizarSesion, CLAVE_ACTIVIDAD, datosDelToken } from './sesion.js'
import useInactividad from './useInactividad.js'
import Dialogo from '../../../shared/ui/Dialogo.jsx'
import Boton from '../../../shared/ui/Boton.jsx'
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
  const { segundos, continuar } = useInactividad(token, terminar)

  return (
    <AuthContext.Provider value={{ token, login, logout, finSesion }}>
      {children}
      {segundos !== null && <div className="aviso-sesion" data-aviso-sesion>
        <Dialogo compacto titulo="Tu sesión está por cerrarse" onCerrar={continuar}>
          <div className="aviso-sesion-contenido">
            <p>Continúa tu sesión para seguir trabajando.</p>
            <p className="aviso-sesion-tiempo" role="timer">{segundos} s restantes</p>
          </div>
          <div className="lab-dialog-footer"><Boton type="button" onClick={continuar}>Continuar sesión</Boton></div>
        </Dialogo>
      </div>}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  return useContext(AuthContext)
}
