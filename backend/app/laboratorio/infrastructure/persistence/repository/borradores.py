"""Operaciones de borradores del resultado de Laboratorio."""
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from sqlalchemy import select
from app.laboratorio.domain.entities import AccionAuditoria, ValorResultadoEntrada, BorradorResultado
from app.laboratorio.infrastructure.persistence.models import AuditoriaAccion, EstudioSolicitado, ParametroPlantilla, ResultadoLaboratorio, DetalleValorResultado, VersionResultado, PlantillaExamenVersion, OpcionParametro, TipoEstudio

class BorradoresResultadosMixin:
    async def guardar_borrador(
        self,
        estudio_id: int,
        valores: tuple[ValorResultadoEntrada, ...],
        observaciones: str | None,
        usuario_id: int,
        responsable_analisis: str,
    ) -> BorradorResultado:
        estudio = (await self.db.execute(
            select(EstudioSolicitado)
            .where(EstudioSolicitado.id == estudio_id)
            .with_for_update()
        )).scalar_one_or_none()
        if estudio is None or estudio.estado != "resultado_en_preparacion":
            raise ValueError("El estudio no está disponible para capturar resultados")
        tipo = await self.db.get(TipoEstudio, estudio.tipo_estudio_id)
        resultado = (await self.db.execute(
            select(ResultadoLaboratorio).where(ResultadoLaboratorio.estudio_id == estudio_id)
        )).scalar_one_or_none()
        if resultado is None:
            plantilla = (await self.db.execute(
                select(PlantillaExamenVersion)
                .where(
                    PlantillaExamenVersion.plantilla_examen_id == tipo.plantilla_examen_id,
                    PlantillaExamenVersion.estado == "activa",
                )
                .order_by(PlantillaExamenVersion.numero_version.desc())
                .limit(1)
            )).scalar_one_or_none()
            if plantilla is None:
                raise ValueError("Este estudio todavía no tiene una plantilla de resultados activa")
            resultado = ResultadoLaboratorio(
                estudio_id=estudio_id,
                plantilla_version_id=plantilla.id,
                observaciones_generales=observaciones,
                responsable_analisis=responsable_analisis.strip(),
                created_by=usuario_id,
                updated_by=usuario_id,
                created_at=datetime.now(timezone.utc),
                updated_at=datetime.now(timezone.utc),
            )
            self.db.add(resultado)
            await self.db.flush()
            version = VersionResultado(
                resultado_id=resultado.id,
                numero_version=1,
                estado="borrador",
                created_by=usuario_id,
                updated_by=usuario_id,
                created_at=datetime.now(timezone.utc),
                updated_at=datetime.now(timezone.utc),
            )
            self.db.add(version)
            await self.db.flush()
        else:
            version = (await self.db.execute(
                select(VersionResultado)
                .where(VersionResultado.resultado_id == resultado.id)
                .order_by(VersionResultado.numero_version.desc())
                .limit(1)
            )).scalar_one()
            if version.estado != "borrador":
                raise ValueError("El resultado publicado no se puede sobrescribir")
            resultado.observaciones_generales = observaciones
            resultado.responsable_analisis = responsable_analisis.strip()
            resultado.updated_by = usuario_id
            resultado.updated_at = datetime.now(timezone.utc)
            version.updated_by = usuario_id
            version.updated_at = datetime.now(timezone.utc)
        parametros = (await self.db.execute(
            select(ParametroPlantilla).where(
                ParametroPlantilla.plantilla_version_id == resultado.plantilla_version_id
            )
        )).scalars().all()
        por_id = {param.id: param for param in parametros}
        detalles_existentes = (await self.db.execute(
            select(DetalleValorResultado).where(
                DetalleValorResultado.version_resultado_id == version.id
            )
        )).scalars().all()
        detalle_por_parametro = {detalle.parametro_id: detalle for detalle in detalles_existentes}
        if len({valor.parametro_id for valor in valores}) != len(valores):
            raise ValueError("No repitas parámetros en el resultado")
        for entrada in valores:
            parametro = por_id.get(entrada.parametro_id)
            if parametro is None:
                raise ValueError("El resultado contiene un parámetro ajeno a su formato")
            valor = entrada.valor.strip() if entrada.valor is not None else ""
            campos = {
                "valor_entero": None,
                "valor_decimal": None,
                "valor_texto": None,
                "valor_cualitativo": None,
            }
            if valor:
                if parametro.tipo_entrada == "cualitativo":
                    opciones = (await self.db.execute(
                        select(OpcionParametro.etiqueta).where(
                            OpcionParametro.parametro_id == parametro.id,
                            OpcionParametro.activo.is_(True),
                        )
                    )).scalars().all()
                    if opciones and valor not in opciones:
                        raise ValueError(f"Selecciona una opción válida para {parametro.nombre}")
                try:
                    if parametro.tipo_entrada == "entero":
                        campos["valor_entero"] = int(valor)
                    elif parametro.tipo_entrada == "decimal":
                        decimal = Decimal(valor.replace(",", "."))
                        if not decimal.is_finite():
                            raise InvalidOperation
                        campos["valor_decimal"] = decimal
                    elif parametro.tipo_entrada in ("texto", "rango"):
                        campos["valor_texto"] = valor
                    elif parametro.tipo_entrada == "cualitativo":
                        campos["valor_cualitativo"] = valor
                    else:
                        raise ValueError("Tipo de parámetro no compatible")
                except (InvalidOperation, ValueError):
                    raise ValueError(f"El valor de {parametro.nombre} no tiene el formato esperado") from None

            detalle = detalle_por_parametro.get(parametro.id)
            if detalle is None:
                detalle = DetalleValorResultado(
                    version_resultado_id=version.id,
                    parametro_id=parametro.id,
                    fuera_de_rango=False,
                )
                self.db.add(detalle)
            for campo, campo_valor in campos.items():
                setattr(detalle, campo, campo_valor)
            detalle.fuera_de_rango = False
        self.db.add(AuditoriaAccion(
            fecha_hora=datetime.now(timezone.utc),
            usuario_id=usuario_id,
            accion=AccionAuditoria.MODIFICAR,
            entidad_afectada="resultado_laboratorio",
            referencia_registro=estudio.referencia,
            detalle={"numero_version": version.numero_version},
        ))
        await self.db.flush()
        return BorradorResultado(estudio_id, version.estado, version.numero_version)
