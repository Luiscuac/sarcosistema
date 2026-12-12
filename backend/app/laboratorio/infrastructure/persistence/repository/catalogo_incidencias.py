"""Operaciones de persistencia de catalogo incidencias."""
from datetime import datetime, timezone
from sqlalchemy import case, exists, select
from app.laboratorio.domain.entities import EstudioCatalogo, EstudioPendiente, IncidenciaNueva, IncidenciaSolicitudNueva
from app.laboratorio.infrastructure.persistence.models import EstudioSolicitado, PlantillaExamenVersion, IncidenciaMuestra, Servicio, Solicitud, TipoEstudio
from app.shared.entities.paciente import Paciente

class CatalogoIncidenciasMixin:
    async def listar_catalogo(self) -> list[EstudioCatalogo]:
        version_activa = exists(
            select(PlantillaExamenVersion.id).where(
                PlantillaExamenVersion.plantilla_examen_id
                == TipoEstudio.plantilla_examen_id,
                PlantillaExamenVersion.estado == "activa",
            )
        )

        statement = (
            select(
                TipoEstudio.id,
                TipoEstudio.codigo,
                TipoEstudio.nombre,
                TipoEstudio.requiere_muestra,
                TipoEstudio.requiere_informe,
                version_activa.label("plantilla_configurada"),
                TipoEstudio.categoria_laboratorio,
            )
            .join(Servicio, Servicio.id == TipoEstudio.servicio_id)
            .where(
                TipoEstudio.activo.is_(True),
                Servicio.activo.is_(True),
                Servicio.codigo == "LAB",
            )
            .order_by(TipoEstudio.nombre, TipoEstudio.codigo)
        )
        rows = (await self.db.execute(statement)).mappings().all()
        return [EstudioCatalogo(**row) for row in rows]

    async def registrar_incidencia(self, incidencia: IncidenciaNueva, usuario_id: int):
        estudio = (await self.db.execute(
            select(EstudioSolicitado).where(EstudioSolicitado.id == incidencia.estudio_id)
            .with_for_update()
        )).scalar_one_or_none()
        if estudio is None or estudio.estado != "pendiente_muestra":
            raise ValueError("Solo se puede registrar una incidencia antes de recibir la muestra")
        registro = IncidenciaMuestra(
            estudio_id=incidencia.estudio_id,
            motivo=incidencia.motivo,
            descripcion=incidencia.descripcion,
            responsable=incidencia.responsable,
            fecha_hora=datetime.now(timezone.utc),
            usuario_id=usuario_id,
        )
        self.db.add(registro)
        estudio.estado = "no_realizado"
        estudio.updated_by = usuario_id
        estudio.updated_at = datetime.now(timezone.utc)
        await self.db.flush()
        return {"motivo": registro.motivo, "descripcion": registro.descripcion,
                "responsable": registro.responsable, "fecha_hora": registro.fecha_hora}

    async def registrar_incidencias_solicitud(self, incidencia: IncidenciaSolicitudNueva, usuario_id: int) -> int:
        if not incidencia.estudio_ids or len(incidencia.estudio_ids) != len(set(incidencia.estudio_ids)):
            raise ValueError("Selecciona estudios distintos para la incidencia")
        estudios = (await self.db.execute(
            select(EstudioSolicitado)
            .join(Servicio, Servicio.id == EstudioSolicitado.servicio_id)
            .where(EstudioSolicitado.id.in_(incidencia.estudio_ids), Servicio.codigo == "LAB")
            .order_by(EstudioSolicitado.id)
            .with_for_update(of=EstudioSolicitado)
        )).scalars().all()
        if len(estudios) != len(incidencia.estudio_ids) or any(
            estudio.solicitud_id != incidencia.solicitud_id for estudio in estudios
        ):
            raise ValueError("Todos los estudios deben pertenecer a esta solicitud de laboratorio")
        if any(estudio.estado != "pendiente_muestra" for estudio in estudios):
            raise ValueError("Solo se puede registrar una incidencia antes de recibir la muestra")
        fecha_hora = datetime.now(timezone.utc)
        for estudio in estudios:
            self.db.add(IncidenciaMuestra(
                estudio_id=estudio.id,
                motivo=incidencia.motivo,
                descripcion=incidencia.descripcion,
                responsable=incidencia.responsable,
                fecha_hora=fecha_hora,
                usuario_id=usuario_id,
            ))
            estudio.estado = "no_realizado"
            estudio.updated_by = usuario_id
            estudio.updated_at = fecha_hora
        await self.db.flush()
        return len(estudios)

    async def listar_pendientes(self) -> list[EstudioPendiente]:
        return await self._listar_estudios(("pendiente_muestra", "resultado_en_preparacion"))

    async def listar_publicados(self) -> list[EstudioPendiente]:
        return await self._listar_estudios(("publicado", "no_realizado"))

    async def _listar_estudios(self, estados: tuple[str, ...]) -> list[EstudioPendiente]:
        prioridad_orden = case((Solicitud.prioridad == "urgente", 0), else_=1)
        statement = (
            select(
                EstudioSolicitado.id.label("estudio_id"),
                EstudioSolicitado.referencia.label("referencia_estudio"),
                Solicitud.id.label("solicitud_id"),
                Solicitud.referencia.label("referencia_solicitud"),
                EstudioSolicitado.paciente_id.label("paciente_id"),
                Paciente.nombre_completo.label("paciente_nombre"),
                TipoEstudio.id.label("tipo_estudio_id"),
                TipoEstudio.nombre.label("tipo_estudio_nombre"),
                TipoEstudio.categoria_laboratorio,
                Solicitud.prioridad,
                EstudioSolicitado.estado,
                Solicitud.fecha_solicitud,
                exists(
                    select(PlantillaExamenVersion.id).where(
                        PlantillaExamenVersion.plantilla_examen_id == TipoEstudio.plantilla_examen_id,
                        PlantillaExamenVersion.estado == "activa",
                    )
                ).label("plantilla_configurada"),
            )
            .join(Solicitud, Solicitud.id == EstudioSolicitado.solicitud_id)
            .join(Paciente, Paciente.id == EstudioSolicitado.paciente_id)
            .join(TipoEstudio, TipoEstudio.id == EstudioSolicitado.tipo_estudio_id)
            .join(Servicio, Servicio.id == EstudioSolicitado.servicio_id)
            .where(
                EstudioSolicitado.estado.in_(estados),
                TipoEstudio.activo.is_(True),
                Servicio.codigo == "LAB",
            )
            .order_by(prioridad_orden, Solicitud.fecha_solicitud, Solicitud.id)
        )
        rows = (await self.db.execute(statement)).mappings().all()
        return [EstudioPendiente(**row) for row in rows]
