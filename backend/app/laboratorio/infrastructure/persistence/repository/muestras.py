"""Operaciones de persistencia de muestras."""
from datetime import datetime, timezone
from uuid import uuid4
from sqlalchemy import select
from app.laboratorio.domain.entities import AccionAuditoria, TomaMuestraNueva, MuestraSolicitudNueva
from app.laboratorio.infrastructure.persistence.models import AuditoriaAccion, EstudioSolicitado, Muestra, MuestraEstudio, Servicio, Solicitud

class MuestrasMixin:
    async def recibir_muestra(self, toma: TomaMuestraNueva, usuario_id: int) -> str:
        solicitud_id = (await self.db.execute(
            select(EstudioSolicitado.solicitud_id)
            .where(EstudioSolicitado.id == toma.estudio_id)
        )).scalar_one_or_none()
        if solicitud_id is None:
            raise ValueError("El estudio no existe")
        return await self.recibir_muestra_solicitud(
            MuestraSolicitudNueva(
                solicitud_id=solicitud_id,
                estudio_ids=(toma.estudio_id,),
                tipo_muestra=toma.tipo_muestra,
                fecha_toma=toma.fecha_toma,
                hora_toma=toma.hora_toma,
                hora_no_registrada=toma.hora_no_registrada,
                responsable_recepcion=toma.responsable_recepcion,
            ),
            usuario_id,
        )

    async def recibir_muestra_solicitud(
        self, toma: MuestraSolicitudNueva, usuario_id: int
    ) -> str:
        if not toma.estudio_ids or len(toma.estudio_ids) != len(set(toma.estudio_ids)):
            raise ValueError("Selecciona estudios distintos para esta muestra")
        solicitud = (await self.db.execute(
            select(Solicitud)
            .where(Solicitud.id == toma.solicitud_id)
            .with_for_update()
        )).scalar_one_or_none()
        if solicitud is None:
            raise ValueError("La solicitud no existe")
        estudios = (await self.db.execute(
            select(EstudioSolicitado)
            .join(Servicio, Servicio.id == EstudioSolicitado.servicio_id)
            .where(
                EstudioSolicitado.id.in_(toma.estudio_ids),
                EstudioSolicitado.solicitud_id == toma.solicitud_id,
                Servicio.codigo == "LAB",
            )
            .order_by(EstudioSolicitado.id)
            .with_for_update(of=EstudioSolicitado)
        )).scalars().all()
        if len(estudios) != len(toma.estudio_ids):
            raise ValueError("Todos los estudios deben pertenecer a esta solicitud de laboratorio")
        if any(estudio.estado != "pendiente_muestra" for estudio in estudios):
            raise ValueError("Uno o más estudios ya tienen muestra o avanzaron de estado")
        if any(estudio.paciente_id != solicitud.paciente_id for estudio in estudios):
            raise ValueError("Los estudios deben pertenecer al paciente de la solicitud")

        referencia = f"MUE-{uuid4().hex[:10].upper()}"
        muestra = Muestra(
            referencia_muestra=referencia,
            paciente_id=solicitud.paciente_id,
            fecha_toma_real=toma.fecha_toma,
            hora_toma_real=toma.hora_toma,
            hora_no_registrada=toma.hora_no_registrada,
            fecha_hora_ingreso_sistema=datetime.now(timezone.utc),
            tipo_muestra=toma.tipo_muestra.strip(),
            responsable_recepcion=toma.responsable_recepcion.strip(),
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
            created_by=usuario_id,
            updated_by=usuario_id,
        )
        self.db.add(muestra)
        await self.db.flush()
        for estudio in estudios:
            self.db.add(MuestraEstudio(muestra_id=muestra.id, estudio_id=estudio.id))
            estudio.estado = "resultado_en_preparacion"
            estudio.updated_by = usuario_id
            estudio.updated_at = datetime.now(timezone.utc)
        self.db.add(AuditoriaAccion(
            fecha_hora=datetime.now(timezone.utc),
            usuario_id=usuario_id,
            accion=AccionAuditoria.CREAR,
            entidad_afectada="muestra",
            referencia_registro=referencia,
            detalle={"solicitud_id": solicitud.id, "estudio_ids": list(toma.estudio_ids)},
        ))
        await self.db.flush()
        return referencia
