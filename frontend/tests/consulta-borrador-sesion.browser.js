// Prueba de navegador con reloj controlado y datos ficticios.
async (page, base = 'http://127.0.0.1:55173', capturar = async () => {}) => {
  const consulta = '/consultas/pacientes/10/nueva'
  let usuario = 7
  let alergias = null
  let recetasEmitidas = 0
  await page.clock.install()
  await page.route('**/test-api/**', async route => {
    const path = new URL(route.request().url()).pathname.slice('/test-api'.length)
    if (path === '/accesos/login') {
      const carga = await page.evaluate(sub => btoa(JSON.stringify({ sub, exp: 2200000000 })), String(usuario))
      return route.fulfill({ json: { access_token: `jwt.${carga}.ficticio` } })
    }
    if (path === '/accesos/yo') return route.fulfill({ json: { id: usuario, identificador_acceso: 'ficticio', rol: 'medico' } })
    if (path === '/consultas/pacientes/10') return route.fulfill({ json: {
      id: 10, codigo_paciente: 'PAC-FICTICIO', nombre_completo: 'Paciente ficticio', fecha_nacimiento: '1990-01-01',
      alergias_medicamentos: alergias,
    } })
    if (path.endsWith('/alergias-medicamentos')) {
      alergias = route.request().postDataJSON().medicamentos
      return route.fulfill({ json: { medicamentos: alergias } })
    }
    if (path.endsWith('/recetas-medicas')) recetasEmitidas++
    if (path === '/consultas' && route.request().method() === 'POST') return route.fulfill({ status: 201, json: { id: 12 } })
    if (path === '/consultas/12') return route.fulfill({ json: { id: 12, paciente_id: 10 } })
    return route.fulfill({ json: [] })
  })

  async function entrar() {
    await page.getByLabel('Usuario *').fill('ficticio')
    await page.getByLabel('Contraseña *').fill('clave-ficticia')
    await page.getByRole('button', { name: 'Ingresar' }).click()
  }
  await page.goto(`${base}/login`)
  await entrar()
  await page.waitForURL(`${base}/consultas`)
  await page.goto(`${base}/consultas/pacientes/10/recetas/nueva`)
  await page.getByRole('button', { name: 'Actualizar alergias' }).click()
  await page.getByLabel('Estado de alergias').selectOption('registradas')
  await page.getByLabel('Nombres genéricos', { exact: false }).fill('Amoxicilina')
  await page.getByRole('button', { name: 'Guardar alergias' }).click()
  await page.getByLabel('Nombre genérico', { exact: false }).fill('AMÓXICILINA + ácido clavulánico')
  await page.getByRole('alert').filter({ hasText: 'La receta coincide con una alergia' }).waitFor()
  if (await page.getByRole('button', { name: 'Revisar y emitir…' }).isEnabled() || recetasEmitidas) {
    throw new Error('La receta con una alergia registrada quedó habilitada')
  }

  await page.goto(`${base}${consulta}`)
  await page.getByRole('heading', { name: 'Nueva consulta' }).waitFor()
  await page.getByRole('tab', { name: /Subjetivo/ }).click()
  await page.getByLabel(/^Motivo de consulta/).fill('Motivo ficticio para recuperar')
  await page.getByText('Borrador guardado en esta pestaña.', { exact: true }).waitFor()
  await page.reload()
  const motivo = page.getByLabel(/^Motivo de consulta/)
  if (await motivo.inputValue() !== 'Motivo ficticio para recuperar') throw new Error('El borrador no sobrevivió a la recarga')

  const aviso = page.getByRole('dialog', { name: 'Tu sesión está por cerrarse' })
  await page.clock.fastForward(14 * 60 * 1000 + 1000)
  await aviso.waitFor()
  await capturar('aviso-sesion', aviso)
  await aviso.getByRole('button', { name: 'Continuar sesión' }).press('Enter')
  await aviso.waitFor({ state: 'hidden' })
  await page.clock.fastForward(14 * 60 * 1000 + 1000)
  await aviso.waitFor()
  await page.mouse.click(8, 8)
  await aviso.waitFor({ state: 'hidden' })
  await page.clock.fastForward(14 * 60 * 1000 + 1000)
  await aviso.waitFor()
  await page.clock.fastForward(61 * 1000)
  await page.waitForURL(`${base}/sesion-cerrada`)
  if (await page.evaluate(() => sessionStorage.getItem('token'))) throw new Error('Quedó un token tras el cierre')
  await page.getByText('Tu sesión se cerró por inactividad.', { exact: false }).waitFor()
  await capturar('sesion-cerrada', page.getByRole('region', { name: 'Sesión cerrada' }))
  await page.getByRole('link', { name: 'Volver al login' }).click()
  await page.waitForURL(`${base}/login`)
  await entrar()
  await page.waitForURL(`${base}${consulta}`)
  if (await motivo.inputValue() !== 'Motivo ficticio para recuperar') throw new Error('El borrador no se recuperó al reingresar')
  await page.getByRole('tab', { name: /Análisis/ }).click()
  await page.getByLabel(/^Diagnóstico principal/).fill('Diagnóstico ficticio')
  await page.getByRole('button', { name: 'Finalizar y guardar consulta…' }).click()
  await page.getByRole('button', { name: 'Finalizar y guardar', exact: true }).click()
  await page.waitForURL(`${base}/consultas/12`)
  if (await page.evaluate(() => sessionStorage.getItem('sarco:consulta:v1:7:10'))) {
    throw new Error('El borrador no se retiró tras finalizar')
  }
  return { alertaReceta: true, recuperacion: true, actividadReiniciaAviso: true, reingreso: true, finalizacion: true }
}
