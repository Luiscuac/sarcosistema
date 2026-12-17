import { Navigate, useLocation } from 'react-router-dom'
import { BotonEnlace } from '../../../shared/ui/Boton.jsx'
import LoginBrand from '../components/LoginBrand.jsx'
import './LoginPage.css'

export default function SesionCerradaPage() {
  const { state } = useLocation()
  if (!state?.reingreso) return <Navigate to="/login" replace />

  return (
    <main className="auth-page">
      <section className="auth-shell auth-session-closed" aria-labelledby="sesion-cerrada-titulo">
        <LoginBrand />
        <h2 id="sesion-cerrada-titulo">Sesión cerrada</h2>
        <p role="status">{state.reingreso.motivo === 'inactividad' ? 'Tu sesión se cerró por inactividad.' : 'Tu sesión venció.'}</p>
        <p>Ingresa con la misma cuenta para retomar tu trabajo.</p>
        <BotonEnlace to="/login" state={state} replace>Volver al login</BotonEnlace>
      </section>
    </main>
  )
}
