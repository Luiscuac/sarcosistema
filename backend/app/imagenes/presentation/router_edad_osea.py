"""Asistente de edad ósea exclusivo del médico, después de la adquisición."""
import logging
from io import BytesIO
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from app.accesos.domain.entities import Usuario
from app.accesos.presentation.dependencies.current_user import usuario_actual
from app.accesos.presentation.dependencies.role_required import requiere_rol
from app.config.database import get_db
from app.config.settings import settings
from app.imagenes.application.edad_osea import EstimarEdadOsea
from app.imagenes.domain.edad_osea import EdadOseaConflicto, EdadOseaInvalida, entrada_estudio
from app.imagenes.infrastructure import edad_osea
from app.imagenes.infrastructure.archivos import leer_archivo_local, raices_archivos
from app.imagenes.infrastructure.persistence.repositorio_edad_osea import RepositorioEdadOseaSql

router = APIRouter(prefix='/edad-osea', tags=['edad-osea'], dependencies=[Depends(requiere_rol('medico'))])
logger = logging.getLogger(__name__)


def get_repositorio(db=Depends(get_db)):
    return RepositorioEdadOseaSql(db)


class SolicitudEstimacion(BaseModel):
    archivo_id: int = Field(gt=0)
    confirma_placa: Literal[True]
    clave: UUID


class RevisionMedica(BaseModel):
    version: int = Field(ge=0)
    decision: Literal['aceptada_como_propuesta', 'corregida', 'rechazada']
    motivo: str = Field(default='', max_length=2000)
    edad_corregida_meses: int | None = Field(default=None, ge=0, le=239, strict=True)


def publico(analisis, detalle=None):
    salida = {k: analisis[k] for k in ('id', 'estudio_id', 'archivo_id', 'edad_osea_meses',
        'edad_cronologica_meses', 'modelo', 'creado_en', 'revisiones', 'version_revision')}
    vigente = True
    if detalle is not None:
        try:
            vigente = entrada_estudio(detalle, analisis['archivo_id'])[1] == analisis['huella_entrada']
        except (LookupError, EdadOseaInvalida):
            vigente = False
    return salida | {'vigente': vigente}


async def _detalle(repo, estudio_id, usuario_id):
    detalle = await repo.detalle(estudio_id, usuario_id)
    if detalle is None:
        raise HTTPException(404, 'Estudio no disponible. Rayos X debe completar la adquisición.')
    return detalle


@router.get('/estudios')
async def listar(pagina: int = Query(default=1, ge=1), paciente_id: int | None = Query(default=None, gt=0),
                 usuario: Usuario = Depends(usuario_actual), repo=Depends(get_repositorio)):
    return {'estudios': await repo.listar(usuario.id, pagina, paciente_id),
            'ia_habilitada': settings.radiology_bone_age_enabled}


@router.get('/estudios/{estudio_id}')
async def detalle(estudio_id: int, usuario: Usuario = Depends(usuario_actual), repo=Depends(get_repositorio)):
    dato = await _detalle(repo, estudio_id, usuario.id)
    historial = [publico(a, dato) for a in await repo.historial(estudio_id, usuario.id)]
    return dato | {'imagenes': [{k: v for k, v in i.items() if k not in ('url_archivo', 'hash_sha256')}
                                for i in dato['imagenes']], 'analisis': historial,
                   'ia_habilitada': settings.radiology_bone_age_enabled}


@router.get('/estudios/{estudio_id}/archivos/{archivo_id}')
async def archivo(estudio_id: int, archivo_id: int, usuario: Usuario = Depends(usuario_actual), repo=Depends(get_repositorio)):
    dato = await _detalle(repo, estudio_id, usuario.id)
    imagen = next((i for i in dato['imagenes'] if i['archivo_id'] == archivo_id), None)
    if imagen is None:
        raise HTTPException(404, 'Placa no disponible en este estudio.')
    try:
        contenido, mime = await run_in_threadpool(leer_archivo_local, raices_archivos(), imagen)
    except ValueError:
        raise HTTPException(409, 'La placa no está disponible o no supera la comprobación de integridad.') from None
    return Response(contenido, media_type=mime, headers={'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff'})


async def predecir(imagen, sexo):
    try:
        contenido, _ = await run_in_threadpool(leer_archivo_local, raices_archivos(), imagen)
    except ValueError:
        raise EdadOseaConflicto('La placa no está disponible o no supera la comprobación de integridad.') from None
    return await run_in_threadpool(edad_osea.estimar_meses, BytesIO(contenido), sexo)


def error_dominio(error):
    return HTTPException(404 if isinstance(error, LookupError) else 409 if isinstance(error, EdadOseaConflicto) else 422, str(error))


@router.post('/estudios/{estudio_id}/estimaciones')
async def estimar(estudio_id: int, datos: SolicitudEstimacion, usuario: Usuario = Depends(usuario_actual), repo=Depends(get_repositorio)):
    if not settings.radiology_bone_age_enabled:
        raise HTTPException(503, 'El asistente de edad ósea está deshabilitado; tus revisiones siguen disponibles.')
    try:
        analisis = await EstimarEdadOsea(repo, predecir, edad_osea.MODELO).ejecutar(
            estudio_id, usuario.id, datos.archivo_id, datos.clave)
        return publico(analisis)
    except (LookupError, EdadOseaInvalida, EdadOseaConflicto) as error:
        raise error_dominio(error) from None
    except edad_osea.PlacaNoAdmitida as error:
        raise HTTPException(422, str(error)) from None
    except edad_osea.InferenciaOcupada as error:
        raise HTTPException(503, str(error), headers={'Retry-After': '5'}) from None
    except Exception as error:
        logger.warning('Estimación de edad ósea no disponible (%s).', type(error).__name__)
        raise HTTPException(503, 'No se pudo estimar la edad ósea. Puedes continuar con tu evaluación médica.') from None


@router.post('/estudios/{estudio_id}/estimaciones/{analisis_id}/revision')
async def revisar(estudio_id: int, analisis_id: UUID, datos: RevisionMedica,
                  usuario: Usuario = Depends(usuario_actual), repo=Depends(get_repositorio)):
    await _detalle(repo, estudio_id, usuario.id)
    try:
        return publico(await repo.revisar(estudio_id, analisis_id, usuario.id, **datos.model_dump()))
    except (LookupError, EdadOseaInvalida, EdadOseaConflicto) as error:
        raise error_dominio(error) from None
