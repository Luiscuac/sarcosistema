"""Repositorio de Laboratorio compuesto por familias de operaciones SQL."""
from sqlalchemy.ext.asyncio import AsyncSession

from .catalogo_incidencias import CatalogoIncidenciasMixin
from .consultas import ConsultasMixin
from .muestras import MuestrasMixin
from .pacientes_solicitudes import PacientesSolicitudesMixin
from .borradores import BorradoresResultadosMixin
from .lectura import LecturaResultadosMixin
from .publicacion import PublicacionResultadosMixin, campos_obligatorios_faltantes


class SqlAlchemyExamenRepository(
    ConsultasMixin,
    CatalogoIncidenciasMixin,
    PacientesSolicitudesMixin,
    MuestrasMixin,
    LecturaResultadosMixin,
    BorradoresResultadosMixin,
    PublicacionResultadosMixin,
):
    """Fachada compatible que re?ne las operaciones del repositorio de Laboratorio."""

    def __init__(self, db: AsyncSession):
        self.db = db


__all__ = ['SqlAlchemyExamenRepository', 'campos_obligatorios_faltantes']
