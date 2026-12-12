"""Operaciones de persistencia de consultas."""
from sqlalchemy import exists, select, text
from app.laboratorio.infrastructure.persistence.models import EstudioSolicitado, Muestra, MuestraEstudio, IncidenciaMuestra, Servicio, Solicitud, TipoEstudio
from app.shared.entities.paciente import Paciente

class ConsultasMixin:
    async def listar_medicos(self, termino: str):
        filas = (await self.db.execute(text("""
            SELECT m.id, t.nombre_completo AS nombre
            FROM public.medico m
            JOIN public.trabajador t ON t.id = m.trabajador_id
            JOIN public.usuario u ON u.trabajador_id = t.id
            JOIN public.rol r ON r.id = u.rol_id
            WHERE m.activo AND t.estado = 'activo'
              AND u.estado = 'activo' AND r.activo AND r.codigo = 'medico'
              AND strpos(lower(t.nombre_completo), lower(:termino)) > 0
            ORDER BY t.nombre_completo, m.id LIMIT 20
        """), {"termino": termino})).mappings().all()
        return [dict(fila) for fila in filas]

    async def _medico_de_usuario(self, usuario_id: int) -> int | None:
        return (await self.db.execute(text("""
            SELECT m.id FROM public.medico m
            JOIN public.usuario u ON u.trabajador_id = m.trabajador_id
            JOIN public.trabajador t ON t.id = m.trabajador_id
            WHERE u.id = :usuario_id AND u.estado = 'activo'
              AND t.estado = 'activo' AND m.activo
        """), {"usuario_id": usuario_id})).scalar_one_or_none()

    async def obtener_solicitud_medico(self, solicitud_id: int, usuario_id: int):
        medico_id = await self._medico_de_usuario(usuario_id)
        if medico_id is None:
            return None
        # Cualquier médico activo consulta la solicitud de laboratorio del paciente, no solo quien la pidió.
        es_laboratorio = (await self.db.execute(
            select(EstudioSolicitado.id).join(Servicio, Servicio.id == EstudioSolicitado.servicio_id)
            .where(EstudioSolicitado.solicitud_id == solicitud_id, Servicio.codigo == "LAB").limit(1)
        )).scalar_one_or_none()
        return await self.obtener_solicitud(solicitud_id) if es_laboratorio is not None else None

    async def obtener_resultado_medico(self, estudio_id: int, usuario_id: int):
        medico_id = await self._medico_de_usuario(usuario_id)
        if medico_id is None:
            return None
        publicado = (await self.db.execute(
            select(EstudioSolicitado.id)
            .join(Servicio, Servicio.id == EstudioSolicitado.servicio_id)
            .where(
                EstudioSolicitado.id == estudio_id,
                EstudioSolicitado.estado == "publicado",
                Servicio.codigo == "LAB",
            )
        )).scalar_one_or_none()
        if publicado is None:
            return None
        resultado = await self.obtener_resultado(estudio_id)
        return resultado if resultado.estado_resultado == "publicado" else None

    async def listar_solicitudes_paciente(self, paciente_id: int, usuario_id: int):
        medico_id = await self._medico_de_usuario(usuario_id)
        if medico_id is None:
            return []
        ids = (await self.db.execute(
            select(Solicitud.id).where(
                Solicitud.paciente_id == paciente_id,
                # Solo solicitudes de laboratorio: la tabla de solicitudes es compartida con imágenes.
                exists().where(EstudioSolicitado.solicitud_id == Solicitud.id,
                               EstudioSolicitado.servicio_id == select(Servicio.id).where(Servicio.codigo == "LAB").scalar_subquery()),
            )
            .order_by(Solicitud.id.desc()).limit(30)
        )).scalars().all()
        return [await self.obtener_solicitud(solicitud_id) for solicitud_id in ids]

    async def obtener_solicitud(self, solicitud_id: int):
        solicitud = await self.db.get(Solicitud, solicitud_id)
        if solicitud is None:
            return None
        paciente = await self.db.get(Paciente, solicitud.paciente_id)
        filas = (await self.db.execute(
            select(EstudioSolicitado, TipoEstudio.nombre, TipoEstudio.categoria_laboratorio, TipoEstudio.codigo)
            .join(TipoEstudio, TipoEstudio.id == EstudioSolicitado.tipo_estudio_id)
            .where(EstudioSolicitado.solicitud_id == solicitud_id)
            .order_by(EstudioSolicitado.id)
        )).all()
        ids = [fila[0].id for fila in filas]
        incidencias = (await self.db.execute(
            select(IncidenciaMuestra)
            .where(IncidenciaMuestra.estudio_id.in_(ids))
            .order_by(IncidenciaMuestra.fecha_hora, IncidenciaMuestra.id)
        )).scalars().all() if ids else []
        incidencias_por_estudio = {}
        for incidencia in incidencias:
            incidencias_por_estudio.setdefault(incidencia.estudio_id, []).append({
                "motivo": incidencia.motivo,
                "descripcion": incidencia.descripcion,
                "responsable": incidencia.responsable,
                "fecha_hora": incidencia.fecha_hora,
            })
        filas_muestra = (await self.db.execute(
            select(Muestra, MuestraEstudio.estudio_id)
            .join(MuestraEstudio, MuestraEstudio.muestra_id == Muestra.id)
            .where(MuestraEstudio.estudio_id.in_(ids))
            .order_by(Muestra.id, MuestraEstudio.estudio_id)
        )).all() if ids else []
        muestras = {}
        for muestra, estudio_id in filas_muestra:
            item = muestras.setdefault(muestra.id, {
                "referencia": muestra.referencia_muestra,
                "tipo_muestra": muestra.tipo_muestra,
                "fecha_toma": muestra.fecha_toma_real,
                "hora_toma": muestra.hora_toma_real,
                "hora_no_registrada": muestra.hora_no_registrada,
                "responsable_recepcion": muestra.responsable_recepcion,
                "estudio_ids": [],
            })
            item["estudio_ids"].append(estudio_id)
        return {
            "id": solicitud.id,
            "referencia": solicitud.referencia,
            "paciente_nombre": paciente.nombre_completo,
            "paciente_documento": paciente.numero_documento,
            "paciente_fecha_nacimiento": paciente.fecha_nacimiento,
            "paciente_sexo": paciente.sexo,
            "fecha_solicitud": solicitud.fecha_solicitud,
            "fecha_registro": solicitud.created_at,
            "referencia_papel_formulario": solicitud.referencia_papel_formulario,
            "procedencia": solicitud.procedencia,
            "establecimiento_solicitante_nombre": solicitud.establecimiento_solicitante_nombre_snapshot,
            "medico_solicitante_nombre": solicitud.medico_solicitante_nombre_snapshot,
            "diagnostico_principal": solicitud.diagnostico_principal,
            "prioridad": solicitud.prioridad,
            "muestras": list(muestras.values()),
            "estudios": [
                {
                    "estudio_id": estudio.id,
                    "referencia_estudio": estudio.referencia,
                    "tipo_estudio_nombre": nombre,
                    "categoria_laboratorio": categoria,
                    "tipo_estudio_codigo": codigo,
                    "estado": estudio.estado,
                    "incidencias": incidencias_por_estudio.get(estudio.id, []),
                }
                for estudio, nombre, categoria, codigo in filas
            ],
        }
