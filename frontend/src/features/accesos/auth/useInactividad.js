import { useEffect, useRef, useState } from 'react'
import { renovarSesion } from '../api/accesosApi.js'
import { CLAVE_ACTIVIDAD, INACTIVIDAD_MS, datosDelToken, estadoSesion } from './sesion.js'

const EVENTOS = ['pointerdown', 'pointermove', 'keydown', 'wheel', 'touchstart', 'input', 'click']

export default function useInactividad(token, terminar) {
  const [segundos, setSegundos] = useState(null)
  const continuar = useRef(null)
  useEffect(() => {
    if (!token) return undefined
    const storage = window.sessionStorage
    if (storage.getItem('token') !== token) return undefined
    const guardada = Number(storage.getItem(CLAVE_ACTIVIDAD))
    let actividad = guardada > 0 ? Math.min(guardada, Date.now()) : Date.now()
    let actividadGuardada = actividad
    storage.setItem(CLAVE_ACTIVIDAD, String(actividad))
    let tokenEnUso = token
    let vence = datosDelToken(token).vence
    let vigente = true
    let renovando = false
    let reintentarDesde = 0

    function comprobar() {
      if (!vigente) return false
      const estado = estadoSesion(Date.now(), actividad, vence)
      if (estado.motivo) {
        vigente = false
        terminar(estado.motivo)
        return false
      }
      setSegundos(estado.segundos)
      return true
    }

    async function registrarActividad() {
      if (!vigente || !comprobar()) return
      actividad = Date.now()
      if (actividad - actividadGuardada >= 1000) {
        storage.setItem(CLAVE_ACTIVIDAD, String(actividad))
        actividadGuardada = actividad
      }
      if (vence - actividad > INACTIVIDAD_MS) setSegundos(null)
      else comprobar()
      if (!vigente || renovando || vence - actividad > INACTIVIDAD_MS || actividad < reintentarDesde) return
      renovando = true
      try {
        const nuevo = await renovarSesion()
        if (!vigente || storage.getItem('token') !== tokenEnUso) return
        const vencimiento = datosDelToken(nuevo).vence
        if (Number.isFinite(vencimiento) && vencimiento > vence) {
          storage.setItem('token', nuevo)
          tokenEnUso = nuevo
          vence = vencimiento
          comprobar()
        }
      } catch (error) {
        if (!vigente || storage.getItem('token') !== tokenEnUso) return
        if (error.response?.status === 401) {
          vigente = false
          terminar('vencida')
        }
        reintentarDesde = Date.now() + 30000
      } finally {
        renovando = false
      }
    }

    const registrarInteraccion = evento => {
      if (!evento.target?.closest?.('[data-aviso-sesion]')) void registrarActividad()
    }
    continuar.current = registrarActividad
    comprobar()
    const intervalo = setInterval(() => { if (vigente) comprobar() }, 1000)
    for (const evento of EVENTOS) window.addEventListener(evento, registrarInteraccion, { passive: true, capture: true })
    window.addEventListener('focus', comprobar)
    document.addEventListener('visibilitychange', comprobar)
    return () => {
      vigente = false
      continuar.current = null
      clearInterval(intervalo)
      for (const evento of EVENTOS) window.removeEventListener(evento, registrarInteraccion, true)
      window.removeEventListener('focus', comprobar)
      document.removeEventListener('visibilitychange', comprobar)
    }
  }, [token, terminar])
  return { segundos: token ? segundos : null, continuar: () => continuar.current?.() }
}
