"""Operaciones de persistencia de pacientes solicitudes."""
from datetime import datetime, timezone
from uuid import uuid4
from sqlalchemy import or_, select, text
from app.laboratorio.domain.entities import EstudioSolicitadoResumen, AccionAuditoria, PacienteNuevo, PacienteResumen, SolicitudCreada, SolicitudNueva
from app.laboratorio.infrastructure.persistence.models import AuditoriaAccion, EstudioSolicitado, Servicio, Solicitud, TipoEstudio
from app.shared.entities.paciente import Paciente

class PacientesSolicitudesMixin:
    async def buscar_pacientes(self, termino: str) -> list[PacienteResumen]:
        termino = termino.strip()
        if not termino:
            return []
        # Escapar también el carácter de escape para buscar texto literal.
        termino = termino.replace("/", "//").replace("%", "/%").replace("_", "/_")
        patron = f"%{termino}%"
        statement = (
            select(
                Paciente.id,
                Paciente.codigo_paciente,
                Paciente.nombre_completo,
                Paciente.numero_documento,
                Paciente.fecha_nacimiento,
                Paciente.sexo,
                Paciente.historia_clinica,
                Paciente.codigo_externo,
                Paciente.telefono,
            )
            .where(
                Paciente.estado == "activo",
                or_(
                    Paciente.nombre_completo.ilike(patron, escape="/"),
                    Paciente.numero_documento.ilike(patron, escape="/"),
                    Paciente.codigo_paciente.ilike(patron, escape="/"),
                    Paciente.historia_clinica.ilike(patron, escape="/"),
                    Paciente.codigo_externo.ilike(patron, escape="/"),
                ),
            )
            .order_by(Paciente.nombre_completo, Paciente.id)
            .limit(30)
        )
        rows = (await self.db.execute(statement)).mappings().all()
        return [PacienteResumen(**row) for row in rows]

    async def crear_paciente(
        self, paciente: PacienteNuevo, usuario_id: int
    ) -> PacienteResumen:
        modelo = Paciente(
            codigo_paciente=f"PAC-{uuid4().hex[:12].upper()}",
            tipo_documento=paciente.tipo_documento,
            numero_documento=paciente.numero_documento,
            sin_documento=paciente.sin_documento,
            historia_clinica=paciente.historia_clinica,
            codigo_externo=paciente.codigo_externo,
            telefono=paciente.telefono,
            nombre_completo=paciente.nombre_completo,
            fecha_nacimiento=paciente.fecha_nacimiento,
            sexo=paciente.sexo,
            estado="activo",
        )
        self.db.add(modelo)
        await self.db.flush()
        self.db.add(
            AuditoriaAccion(
                fecha_hora=datetime.now(timezone.utc),
                usuario_id=usuario_id,
                accion=AccionAuditoria.CREAR,
                entidad_afectada="paciente",
                referencia_registro=str(modelo.id),
                detalle={"codigo_paciente": modelo.codigo_paciente},
            )
        )
        await self.db.flush()
        return PacienteResumen(
            id=modelo.id,
            codigo_paciente=modelo.codigo_paciente,
            nombre_completo=modelo.nombre_completo,
            numero_documento=modelo.numero_documento,
            fecha_nacimiento=modelo.fecha_nacimiento,
            sexo=modelo.sexo,
            historia_clinica=modelo.historia_clinica,
            codigo_externo=modelo.codigo_externo,
            telefono=modelo.telefono,
        )

    async def crear_solicitud(
        self, solicitud: SolicitudNueva, usuario_id: int
    ) -> SolicitudCreada:
        existente = (
            await self.db.execute(
                select(Solicitud).where(
                    Solicitud.clave_idempotencia == solicitud.clave_idempotencia
                )
            )
        ).scalar_one_or_none()
        if existente is not None:
            filas = (
                await self.db.execute(
                    select(EstudioSolicitado, TipoEstudio.nombre)
                    .join(TipoEstudio, TipoEstudio.id == EstudioSolicitado.tipo_estudio_id)
                    .where(EstudioSolicitado.solicitud_id == existente.id)
                    .order_by(EstudioSolicitado.id)
                )
            ).all()
            ids_existentes = tuple(sorted(fila[0].tipo_estudio_id for fila in filas))
            if (
                existente.paciente_id != solicitud.paciente_id
                or ids_existentes != tuple(sorted(solicitud.tipo_estudio_ids))
                or existente.medico_solicitante_id != solicitud.medico_solicitante_id
                or existente.medico_solicitante_nombre_snapshot != solicitud.medico_solicitante_nombre.strip()
                or existente.created_by != usuario_id
                or (solicitud.fecha_solicitud_explicita and existente.fecha_solicitud != solicitud.fecha_solicitud)
                or existente.prioridad != solicitud.prioridad
                or existente.referencia_papel_formulario != solicitud.referencia_papel_formulario
                or existente.establecimiento_solicitante_nombre_snapshot
                != solicitud.establecimiento_solicitante_nombre
                or existente.diagnostico_principal != solicitud.diagnostico_principal
            ):
                raise ValueError("La clave de envío ya se usó con otros datos")
            paciente = await self.db.get(Paciente, existente.paciente_id)
            return SolicitudCreada(
                id=existente.id,
                referencia=existente.referencia,
                paciente_id=existente.paciente_id,
                paciente_nombre=paciente.nombre_completo,
                fecha_solicitud=existente.fecha_solicitud,
                prioridad=existente.prioridad,
                estudios=tuple(
                    EstudioSolicitadoResumen(
                        id=fila[0].id,
                        referencia=fila[0].referencia,
                        tipo_estudio_id=fila[0].tipo_estudio_id,
                        tipo_estudio_nombre=fila[1],
                        estado=fila[0].estado,
                    )
                    for fila in filas
                ),
            )

        paciente = await self.db.get(Paciente, solicitud.paciente_id)
        if paciente is None or paciente.estado != "activo":
            raise ValueError("El paciente no existe o está inactivo")

        tipos = (
            await self.db.execute(
                select(TipoEstudio.id, TipoEstudio.nombre, TipoEstudio.servicio_id)
                .join(Servicio, Servicio.id == TipoEstudio.servicio_id)
                .where(
                    TipoEstudio.id.in_(solicitud.tipo_estudio_ids),
                    TipoEstudio.activo.is_(True),
                    Servicio.activo.is_(True),
                    Servicio.codigo == "LAB",
                )
            )
        ).all()
        if len(tipos) != len(solicitud.tipo_estudio_ids):
            raise ValueError("Uno o más estudios no están disponibles en el catálogo del laboratorio")
        tipos_por_id = {tipo.id: tipo for tipo in tipos}

        medico_nombre = solicitud.medico_solicitante_nombre.strip()
        if solicitud.procedencia == "este_centro":
            medico = (await self.db.execute(text("""
                SELECT t.nombre_completo FROM public.medico m
                JOIN public.trabajador t ON t.id = m.trabajador_id
                JOIN public.usuario u ON u.trabajador_id = t.id
                JOIN public.rol r ON r.id = u.rol_id
                WHERE m.id = :medico_id AND m.activo AND t.estado = 'activo'
                  AND u.estado = 'activo' AND r.activo AND r.codigo = 'medico'
            """), {"medico_id": solicitud.medico_solicitante_id})).scalar_one_or_none()
            if medico is None:
                raise ValueError("Selecciona un médico activo de Sarcobamba")
            medico_nombre = medico

        referencia = f"SOL-{solicitud.fecha_solicitud:%y%m%d}-{uuid4().hex[:6].upper()}"
        modelo = Solicitud(
            referencia=referencia,
            paciente_id=solicitud.paciente_id,
            referencia_papel_formulario=solicitud.referencia_papel_formulario,
            procedencia=solicitud.procedencia,
            fecha_solicitud=solicitud.fecha_solicitud,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
            establecimiento_solicitante_nombre_snapshot=solicitud.establecimiento_solicitante_nombre,
            medico_solicitante_id=solicitud.medico_solicitante_id,
            medico_solicitante_nombre_snapshot=medico_nombre,
            diagnostico_principal=solicitud.diagnostico_principal,
            prioridad=solicitud.prioridad,
            clave_idempotencia=solicitud.clave_idempotencia,
            created_by=usuario_id,
            updated_by=usuario_id,
        )
        self.db.add(modelo)
        await self.db.flush()

        estudios_creados = []
        for tipo_id in solicitud.tipo_estudio_ids:
            tipo = tipos_por_id[tipo_id]
            estudio = EstudioSolicitado(
                referencia=f"EST-{uuid4().hex[:10].upper()}",
                solicitud_id=modelo.id,
                paciente_id=solicitud.paciente_id,
                servicio_id=tipo.servicio_id,
                tipo_estudio_id=tipo.id,
                estado="pendiente_muestra",
                created_by=usuario_id,
                updated_by=usuario_id,
                created_at=datetime.now(timezone.utc),
                updated_at=datetime.now(timezone.utc),
            )
            self.db.add(estudio)
            await self.db.flush()
            estudios_creados.append(
                EstudioSolicitadoResumen(
                    id=estudio.id,
                    referencia=estudio.referencia,
                    tipo_estudio_id=tipo.id,
                    tipo_estudio_nombre=tipo.nombre,
                    estado=estudio.estado,
                )
            )

        self.db.add(
            AuditoriaAccion(
                fecha_hora=datetime.now(timezone.utc),
                usuario_id=usuario_id,
                accion=AccionAuditoria.CREAR,
                entidad_afectada="solicitud",
                referencia_registro=referencia,
                detalle={
                    "cantidad_estudios": len(estudios_creados),
                    "prioridad": solicitud.prioridad,
                },
            )
        )
        await self.db.flush()
        return SolicitudCreada(
            id=modelo.id,
            referencia=modelo.referencia,
            paciente_id=paciente.id,
            paciente_nombre=paciente.nombre_completo,
            fecha_solicitud=modelo.fecha_solicitud,
            prioridad=modelo.prioridad,
            estudios=tuple(estudios_creados),
        )
