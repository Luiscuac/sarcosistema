import { Link } from 'react-router-dom'
import '../pages/consultas.css'

export default function ConsultasLayout({ usuario, logout, children, area = 'consultas' }) {
  const rayosX = area === 'rayos-x'
  const analisis = area === 'analisis'
  return <main className={`med-page${rayosX ? ' rx-page' : ''}${analisis ? ' med-page-analysis' : ''}`}>
    {!analisis && <aside className="med-sidebar">
      <div className="med-sidebar-heading"><strong>SarcoSistema</strong><span>{rayosX ? 'RAYOS X · TÓRAX' : 'CONSULTA MÉDICA'}</span></div>
      <nav aria-label="Módulo médico">
        {rayosX ? <>
          <span className="med-nav-active" aria-current="page">Rayos X</span>
          <Link to="/consultas">Consulta médica</Link>
        </> : <>
          <Link className="med-nav-active" aria-current="page" to="/consultas">Pacientes y consultas</Link>
          <Link to="/imagenes/rayos-x">Rayos X</Link>
        </>}
      </nav>
      <button className="med-signout" type="button" onClick={logout}>Cerrar sesión</button>
    </aside>}
    <div className="med-main">
      <header className="med-topbar"><span>{analisis ? 'ANÁLISIS DEL HISTORIAL' : rayosX ? 'ESTUDIOS RADIOLÓGICOS' : 'CONSULTA EXTERNA'}</span><div><strong>{usuario.identificador_acceso}</strong>{analisis && <button className="med-topbar-signout" type="button" onClick={logout}>Cerrar sesión</button>}</div></header>
      <section className={`med-content${area === 'analisis' ? ' med-content-wide' : ''}`}>{children}</section>
    </div>
  </main>
}
