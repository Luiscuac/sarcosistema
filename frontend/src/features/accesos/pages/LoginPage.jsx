import { useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { iniciarSesion, obtenerUsuarioActual } from '../api/accesosApi.js'
import { useAuth } from '../auth/AuthContext.jsx'
import { destinoDeRol } from '../auth/destinos.js'
import { destinoDeReingreso } from '../auth/sesion.js'
import LoginBrand from '../components/LoginBrand.jsx'
import LoginForm from '../components/LoginForm.jsx'
import './LoginPage.css'

export default function LoginPage() {
  const { login, logout } = useAuth()
  const navigate = useNavigate()
  const reingreso = useLocation().state?.reingreso
  const [error, setError] = useState('')
  const [enviando, setEnviando] = useState(false)

  async function iniciarSesionUsuario(credenciales) {
    setError('')
    setEnviando(true)
    let credencialesValidadas = false

    try {
      const sesion = await iniciarSesion(credenciales)
      credencialesValidadas = true
      login(sesion.access_token)

      const perfil = await obtenerUsuarioActual()
      navigate(destinoDeReingreso(reingreso, perfil.id) ?? destinoDeRol(perfil.rol), { replace: true })
    } catch (err) {
      logout()
      setError(
        credencialesValidadas
          ? 'No se pudo verificar la sesión. Inténtalo de nuevo.'
          : err.response?.status === 401
            ? 'Usuario o contraseña incorrectos.'
            : 'No se pudo iniciar sesión. Inténtalo de nuevo.',
      )
    } finally {
      setEnviando(false)
    }
  }

  return (
    <main className="auth-page">
      <div className="auth-shell">
        <LoginBrand />
        {reingreso && <p role="status" className="session-status">
          {reingreso.motivo === 'inactividad' ? 'Tu sesión se cerró por inactividad.' : 'Tu sesión venció.'}{' '}
          Ingresa con la misma cuenta para volver a tu pantalla anterior.
        </p>}
        <LoginForm
          error={error}
          enviando={enviando}
          onSubmit={iniciarSesionUsuario}
        />
      </div>
    </main>
  )
}
