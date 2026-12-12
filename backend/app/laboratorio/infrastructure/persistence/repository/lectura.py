"""Operaciones de lectura del resultado de Laboratorio."""
from sqlalchemy import select
from app.laboratorio.domain.entities import ParametroResultado, ResultadoEstudio
from app.laboratorio.infrastructure.persistence.models import EstudioSolicitado, ParametroPlantilla, ResultadoLaboratorio, SeccionPlantilla, DetalleValorResultado, VersionResultado, PlantillaExamenVersion, OpcionParametro, Servicio, TipoEstudio
from app.shared.entities.paciente import Paciente

class LecturaResultadosMixin:
    async def obtener_resultado(self, estudio_id: int) -> ResultadoEstudio:
        fila = (await self.db.execute(
            select(
                EstudioSolicitado,
                TipoEstudio.nombre.label("estudio_nombre"),
                Paciente.nombre_completo.label("paciente_nombre"),
                TipoEstudio.plantilla_examen_id,
            )
            .join(TipoEstudio, TipoEstudio.id == EstudioSolicitado.tipo_estudio_id)
            .join(Paciente, Paciente.id == EstudioSolicitado.paciente_id)
            .join(Servicio, Servicio.id == EstudioSolicitado.servicio_id)
            .where(EstudioSolicitado.id == estudio_id, Servicio.codigo == "LAB")
        )).one_or_none()
        if fila is None:
            raise ValueError("El estudio no existe en el laboratorio")

        estudio, nombre, paciente_nombre, plantilla_id = fila
        version_plantilla = None
        parametros: list[ParametroResultado] = []
        if plantilla_id is not None:
            version_plantilla = (await self.db.execute(
                select(PlantillaExamenVersion)
                .where(
                    PlantillaExamenVersion.plantilla_examen_id == plantilla_id,
                    PlantillaExamenVersion.estado == "activa",
                )
                .order_by(PlantillaExamenVersion.numero_version.desc())
                .limit(1)
            )).scalar_one_or_none()

        resultado = (await self.db.execute(
            select(ResultadoLaboratorio).where(ResultadoLaboratorio.estudio_id == estudio_id)
        )).scalar_one_or_none()
        version = None
        if resultado is not None:
            version = (await self.db.execute(
                select(VersionResultado)
                .where(VersionResultado.resultado_id == resultado.id)
                .order_by(VersionResultado.numero_version.desc())
                .limit(1)
            )).scalar_one_or_none()
            # Cada resultado conserva la versión de formato con la que se creó.
            version_plantilla = await self.db.get(
                PlantillaExamenVersion, resultado.plantilla_version_id
            )

        if version_plantilla is not None:
            filas_parametros = (await self.db.execute(
                select(ParametroPlantilla, SeccionPlantilla.nombre.label("seccion"))
                .outerjoin(SeccionPlantilla, SeccionPlantilla.id == ParametroPlantilla.seccion_id)
                .where(ParametroPlantilla.plantilla_version_id == version_plantilla.id)
                .order_by(SeccionPlantilla.orden, ParametroPlantilla.orden)
            )).all()
            opciones = (await self.db.execute(
                select(OpcionParametro)
                .join(ParametroPlantilla, ParametroPlantilla.id == OpcionParametro.parametro_id)
                .where(ParametroPlantilla.plantilla_version_id == version_plantilla.id,
                       OpcionParametro.activo.is_(True))
                .order_by(OpcionParametro.parametro_id, OpcionParametro.orden)
            )).scalars().all()
            opciones_por_parametro = {}
            for opcion in opciones:
                opciones_por_parametro.setdefault(opcion.parametro_id, []).append(opcion.etiqueta)
            valores = {}
            if version is not None:
                detalles = (await self.db.execute(
                    select(DetalleValorResultado).where(
                        DetalleValorResultado.version_resultado_id == version.id
                    )
                )).scalars().all()
                for detalle in detalles:
                    valor = next((v for v in (
                        detalle.valor_entero, detalle.valor_decimal,
                        detalle.valor_texto, detalle.valor_cualitativo,
                    ) if v is not None), None)
                    if valor is not None:
                        valores[detalle.parametro_id] = str(valor)
            parametros = [
                ParametroResultado(
                    id=param.id,
                    codigo=param.codigo,
                    nombre=param.nombre,
                    tipo_entrada=param.tipo_entrada,
                    unidad=param.unidad,
                    rango_referencia=param.rango_referencia_texto,
                    obligatorio=param.obligatorio,
                    orden=param.orden,
                    seccion=seccion,
                    valor=valores.get(param.id),
                    opciones=tuple(opciones_por_parametro.get(param.id, ())),
                )
                for param, seccion in filas_parametros
            ]

        return ResultadoEstudio(
            estudio_id=estudio.id,
            referencia_estudio=estudio.referencia,
            paciente_nombre=paciente_nombre,
            tipo_estudio_nombre=nombre,
            estado_estudio=estudio.estado,
            estado_resultado=version.estado if version else None,
            numero_version=version.numero_version if version else None,
            plantilla_configurada=version_plantilla is not None and bool(parametros),
            observaciones=resultado.observaciones_generales if resultado else None,
            responsable_analisis=resultado.responsable_analisis if resultado else None,
            responsable_publicacion=version.responsable_publicacion if version else None,
            parametros=tuple(parametros),
        )
