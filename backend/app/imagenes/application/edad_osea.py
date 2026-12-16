"""Estimación pedida por el médico; no modifica ni publica informes."""
from typing import Protocol

from app.imagenes.domain.edad_osea import EdadOseaConflicto, entrada_estudio


class RepositorioEdadOsea(Protocol):
    async def detalle(self, estudio_id, usuario_id, bloquear=False): ...
    async def por_clave(self, usuario_id, clave): ...
    async def guardar(self, estudio_id, usuario_id, clave, entrada, huella, meses, resultado, modelo): ...


class EstimarEdadOsea:
    def __init__(self, repositorio: RepositorioEdadOsea, predecir, modelo):
        self.repo, self.predecir, self.modelo = repositorio, predecir, modelo

    async def ejecutar(self, estudio_id, usuario_id, archivo_id, clave):
        detalle = await self.repo.detalle(estudio_id, usuario_id)
        if detalle is None:
            raise LookupError('Estudio no disponible. Rayos X debe completar la adquisición.')
        entrada, huella, meses = entrada_estudio(detalle, archivo_id)
        anterior = await self.repo.por_clave(usuario_id, clave)
        if anterior:
            if anterior['estudio_id'] != estudio_id or anterior['huella_entrada'] != huella:
                raise EdadOseaConflicto('El reintento corresponde a otra placa o a datos que cambiaron.')
            return anterior
        imagen = next(i for i in detalle['imagenes'] if i['archivo_id'] == archivo_id)
        resultado = await self.predecir(imagen, entrada['sexo'])
        return await self.repo.guardar(estudio_id, usuario_id, clave, entrada, huella, meses, resultado, self.modelo)
