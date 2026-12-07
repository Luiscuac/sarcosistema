"""Enlaces QR permanentes a copias inmutables de informes individuales."""
import hashlib
import json
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.accesos.domain.entities import Usuario
from app.accesos.presentation.dependencies.current_user import usuario_actual
from app.config.database import get_db
from app.consultas.domain.entities import CLINICOS
from app.consultas.infrastructure.persistence.repository import SqlAlchemyConsultaRepository
from app.imagenes.domain.ecografia import ORGANOS
from app.imagenes.infrastructure.persistence.repositorio_ecografia import RepositorioImagenSql
from app.laboratorio.application.use_cases.service import LaboratorioService
from app.laboratorio.infrastructure.persistence.repository import SqlAlchemyExamenRepository

router = APIRouter(prefix='/informes', tags=['enlaces permanentes de informes'])
TIPOS = {'consulta', 'laboratorio', 'ecografia', 'receta'}


async def _cargar_informe(tipo: str, identificador: int, db: AsyncSession,
                          usuario: Usuario | None = None):
    """Devuelve la referencia, versión y copia pública de un único informe."""
    if tipo == 'consulta':
        if usuario and usuario.rol != 'medico':
            raise HTTPException(403, 'Tu perfil no puede compartir informes de consulta.')
        consulta = await SqlAlchemyConsultaRepository(db).obtener_consulta(identificador)
        if consulta is None or consulta.get('estado') != 'cerrada':
            raise HTTPException(404, 'La consulta finalizada no está disponible.')
        copia = {
            'id': consulta['id'], 'estado': consulta['estado'],
            'fecha_hora_inicio': consulta.get('fecha_hora_inicio'),
            'medico_nombre': consulta.get('medico_nombre'),
            'paciente': {campo: consulta.get('paciente', {}).get(campo)
                         for campo in ('nombre_completo', 'historia_clinica', 'numero_documento')},
        }
        # presentar_consulta expone los campos clínicos al nivel raíz.
        copia.update({campo: consulta.get(campo) for campo in CLINICOS})
        return str(identificador), copia

    if tipo == 'laboratorio':
        if usuario and usuario.rol not in {'laboratorio', 'medico'}:
            raise HTTPException(403, 'Tu perfil no puede compartir informes de laboratorio.')
        servicio = LaboratorioService(SqlAlchemyExamenRepository(db))
        try:
            informe = (await servicio.obtener_informe_medico(identificador, usuario.id)
                       if usuario and usuario.rol == 'medico'
                       else await servicio.obtener_informe(identificador))
        except ValueError:
            informe = None
        if informe is None:
            raise HTTPException(404, 'El informe final no está disponible.')
        return hashlib.sha256(json.dumps(informe, sort_keys=True, default=str).encode()).hexdigest(), informe

    if tipo == 'ecografia':
        if usuario and usuario.rol not in {'imagenes', 'medico'}:
            raise HTTPException(403, 'Tu perfil no puede compartir informes de ecografía.')
        estudio = await RepositorioImagenSql(db).obtener_estudio(identificador)
        if (estudio is None or not estudio.tipo_estudio_nombre.casefold().startswith('ecograf')
                or estudio.informe is None or estudio.informe.estado not in {'publicado', 'rectificado'}):
            raise HTTPException(404, 'El informe publicado no está disponible.')
        copia = {
            'referencia': estudio.referencia_estudio,
            'tipo_estudio_nombre': estudio.tipo_estudio_nombre,
            'paciente_nombre': estudio.paciente_nombre,
            'codigo_paciente': estudio.codigo_paciente,
            'historia_clinica': estudio.historia_clinica,
            'fecha_nacimiento': estudio.fecha_nacimiento,
            'medico_solicitante': estudio.medico_solicitante,
            'fecha_solicitud': estudio.fecha_solicitud,
            'informe': {
                'id': estudio.informe.id,
                'descripcion_texto': estudio.informe.descripcion_texto,
                'datos_ecografia': estudio.informe.datos_ecografia,
                'fecha_hora_publicacion': estudio.informe.fecha_hora_publicacion,
            },
            'organos': list(ORGANOS.get(estudio.tipo_estudio_codigo, ())),
        }
        return str(estudio.informe.id), copia

    if tipo == 'receta':
        if usuario and usuario.rol not in {'farmacia', 'medico'}:
            raise HTTPException(403, 'Tu perfil no puede compartir esta receta.')
        filtro_medico = "AND (:rol <> 'medico' OR r.registrado_por=:usuario)" if usuario else ''
        parametros = {'id': identificador}
        if usuario:
            parametros.update(rol=usuario.rol, usuario=usuario.id)
        fila = (await db.execute(text(f"""SELECT r.id, r.numero_receta, r.historia_clinica,
                r.fecha, r.publicado_en, r.diagnostico_principal, r.medicamentos,
                r.prescriptor, p.nombre_completo AS paciente
            FROM public.receta_enfermeria r JOIN public.paciente p ON p.id=r.paciente_id
            WHERE r.id=:id AND r.estado='publicado' {filtro_medico}"""),
            parametros)).mappings().one_or_none()
        if fila is None:
            raise HTTPException(404, 'La receta publicada no está disponible.')
        return str(identificador), dict(fila)

    raise HTTPException(404, 'Tipo de informe no disponible.')


async def guardar_enlace_permanente(tipo: str, identificador: int, db: AsyncSession,
                                     usuario: Usuario | None = None) -> str:
    version, copia = await _cargar_informe(tipo, identificador, db, usuario)
    existente = (await db.execute(text("""SELECT id FROM public.informe_enlace_permanente
        WHERE tipo=:tipo AND referencia_id=:referencia AND version_clave=:version"""),
        {'tipo': tipo, 'referencia': identificador, 'version': version})).scalar_one_or_none()
    if existente is None:
        enlace_id = uuid4()
        await db.execute(text("""INSERT INTO public.informe_enlace_permanente
            (id, tipo, referencia_id, version_clave, copia_informe, usuario_creacion_id)
            VALUES (:id, :tipo, :referencia, :version, CAST(:copia AS jsonb), :usuario)
            ON CONFLICT (tipo, referencia_id, version_clave) DO NOTHING"""), {
                'id': enlace_id, 'tipo': tipo, 'referencia': identificador,
                'version': version, 'copia': json.dumps(copia, ensure_ascii=False, default=str),
                'usuario': usuario.id if usuario else None,
            })
        existente = (await db.execute(text("""SELECT id FROM public.informe_enlace_permanente
            WHERE tipo=:tipo AND referencia_id=:referencia AND version_clave=:version"""),
            {'tipo': tipo, 'referencia': identificador, 'version': version})).scalar_one()
    return str(existente)


@router.get('/{tipo}/{identificador}/enlace-permanente')
async def obtener_enlace_permanente(
    tipo: str, identificador: int, usuario: Usuario = Depends(usuario_actual),
    db: AsyncSession = Depends(get_db),
):
    if tipo not in TIPOS:
        raise HTTPException(404, 'Tipo de informe no disponible.')
    version, _ = await _cargar_informe(tipo, identificador, db, usuario)
    existente = (await db.execute(text("""SELECT id FROM public.informe_enlace_permanente
        WHERE tipo=:tipo AND referencia_id=:referencia AND version_clave=:version"""),
        {'tipo': tipo, 'referencia': identificador, 'version': version})).scalar_one_or_none()
    if existente is None:
        raise HTTPException(404, 'El QR todavía no está disponible para este informe.')
    return {'token': str(existente)}


@router.post('/{tipo}/{identificador}/enlace-permanente')
async def crear_si_falta_enlace_permanente(
    tipo: str, identificador: int, usuario: Usuario = Depends(usuario_actual),
    db: AsyncSession = Depends(get_db),
):
    """Crea el enlace solo si falta; sirve para informes finalizados antes de esta función."""
    if tipo not in TIPOS:
        raise HTTPException(404, 'Tipo de informe no disponible.')
    token = await guardar_enlace_permanente(tipo, identificador, db, usuario)
    return {'token': token}


@router.get('/descarga-permanente/{token}')
async def obtener_informe_permanente(
    token: str, response: Response, db: AsyncSession = Depends(get_db),
):
    try:
        enlace_id = UUID(token)
    except ValueError:
        raise HTTPException(404, 'Enlace de informe no encontrado.') from None
    fila = (await db.execute(text("""SELECT id, tipo, referencia_id, version_clave, copia_informe
        FROM public.informe_enlace_permanente WHERE id=:id"""), {'id': enlace_id})).mappings().one_or_none()
    if fila is None:
        raise HTTPException(404, 'Enlace de informe no encontrado.')
    # El enlace se invalida y su copia se elimina si el informe de origen ya no existe.
    try:
        if fila['tipo'] == 'ecografia':
            version_existe = (await db.execute(text("""SELECT 1 FROM public.informe_imagen
                WHERE id=:version AND estudio_id=:estudio AND estado IN ('publicado','rectificado')"""),
                {'version': int(fila['version_clave']), 'estudio': fila['referencia_id']})).scalar_one_or_none()
            if not version_existe:
                raise HTTPException(404, 'El informe ya no existe.')
        else:
            await _cargar_informe(fila['tipo'], fila['referencia_id'], db)
    except HTTPException:
        raise HTTPException(410, 'El informe ya no existe.') from None
    response.headers['Cache-Control'] = 'no-store, private'
    response.headers['Referrer-Policy'] = 'no-referrer'
    return {'tipo': fila['tipo'], 'informe': fila['copia_informe']}
