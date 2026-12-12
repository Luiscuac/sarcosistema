"""Operaciones de publicacion del resultado de Laboratorio."""
from datetime import datetime, timezone
from sqlalchemy import select
from app.laboratorio.domain.entities import AccionAuditoria, BorradorResultado
from app.laboratorio.infrastructure.persistence.models import AuditoriaAccion, EstudioSolicitado, ParametroPlantilla, ResultadoLaboratorio, DetalleValorResultado, VersionResultado


def campos_obligatorios_faltantes(parametros, detalles) -> list[str]:
    """Un registro de detalle vacío no equivale a un resultado informado."""
    informados = {
        detalle.parametro_id
        for detalle in detalles
        if any(
            valor is not None and (not isinstance(valor, str) or bool(valor.strip()))
            for valor in (
                detalle.valor_entero,
                detalle.valor_decimal,
                detalle.valor_texto,
                detalle.valor_cualitativo,
            )
        )
    }
    return [p.nombre for p in parametros if p.obligatorio and p.id not in informados]

class PublicacionResultadosMixin:
    async def publicar_resultado(self, estudio_id: int, usuario_id: int, responsable_publicacion: str) -> BorradorResultado:
        estudio = (await self.db.execute(
            select(EstudioSolicitado)
            .where(EstudioSolicitado.id == estudio_id)
            .with_for_update()
        )).scalar_one_or_none()
        if estudio is None or estudio.estado != "resultado_en_preparacion":
            raise ValueError("El estudio no está disponible para publicación")
        resultado = (await self.db.execute(
            select(ResultadoLaboratorio).where(ResultadoLaboratorio.estudio_id == estudio_id)
        )).scalar_one_or_none()
        if resultado is None:
            raise ValueError("Guarda primero el borrador del resultado")
        if resultado.responsable_analisis != responsable_publicacion.strip():
            raise ValueError("Guarda el nombre del profesional responsable antes de publicar")
        version = (await self.db.execute(
            select(VersionResultado)
            .where(VersionResultado.resultado_id == resultado.id)
            .order_by(VersionResultado.numero_version.desc())
            .limit(1)
        )).scalar_one_or_none()
        if version is None or version.estado != "borrador":
            raise ValueError("No hay un borrador pendiente de revisión")
        parametros = (await self.db.execute(
            select(ParametroPlantilla).where(
                ParametroPlantilla.plantilla_version_id == resultado.plantilla_version_id
            )
        )).scalars().all()
        detalles = (await self.db.execute(
            select(DetalleValorResultado).where(
                DetalleValorResultado.version_resultado_id == version.id
            )
        )).scalars().all()
        faltantes = campos_obligatorios_faltantes(parametros, detalles)
        if faltantes:
            raise ValueError("Faltan campos obligatorios: " + ", ".join(faltantes))
        version.estado = "publicado"
        version.usuario_publicacion_id = usuario_id
        version.responsable_publicacion = responsable_publicacion.strip()
        version.fecha_hora_publicacion = datetime.now(timezone.utc)
        version.updated_by = usuario_id
        version.updated_at = datetime.now(timezone.utc)
        estudio.estado = "publicado"
        estudio.updated_by = usuario_id
        estudio.updated_at = datetime.now(timezone.utc)
        self.db.add(AuditoriaAccion(
            fecha_hora=datetime.now(timezone.utc),
            usuario_id=usuario_id,
            accion=AccionAuditoria.PUBLICAR,
            entidad_afectada="resultado_laboratorio",
            referencia_registro=estudio.referencia,
            detalle={"numero_version": version.numero_version},
        ))
        await self.db.flush()
        return BorradorResultado(estudio_id, version.estado, version.numero_version)
