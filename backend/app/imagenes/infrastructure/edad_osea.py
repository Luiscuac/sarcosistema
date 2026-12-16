"""Inferencia local del ensamble Ian Pan, sin descargas en ejecución."""

from functools import lru_cache
from hashlib import file_digest
from math import isfinite
from pathlib import Path
from threading import Lock

REVISION = 'ac5c95d694bc4b9add0b46cef221f74eb88bea79'
MODELO = f'Ian Pan · ConvNeXtV2 Tiny (3 modelos) · {REVISION[:7]}'
HASH_PESOS = '2ac6cd24258802e23a9233f824f4670de4aece4523681511a03d0841a06cc2fc'
RUTA_PESOS = Path(__file__).resolve().parents[3] / '.models/edad-osea/ianpan/model.safetensors'
_turno = Lock()


class PlacaNoAdmitida(ValueError):
    pass


class InferenciaOcupada(RuntimeError):
    pass


def _entrada(archivo):
    import numpy as np
    from PIL import Image, UnidentifiedImageError
    from app.imagenes.infrastructure.modelo_edad_osea_ensamble import preparar_entrada

    try:
        with Image.open(archivo) as imagen:
            if (imagen.format not in {'PNG', 'JPEG'} or imagen.mode not in {'L', 'RGB', 'P'}
                    or min(imagen.size) < 128 or imagen.width * imagen.height > 25_000_000):
                raise PlacaNoAdmitida('Usa una placa PNG o JPEG de 8 bits y de hasta 25 megapíxeles.')
            pixeles = np.asarray(imagen.convert('L'))
    except (OSError, UnidentifiedImageError, Image.DecompressionBombError) as error:
        raise PlacaNoAdmitida('No se pudo leer la radiografía.') from error
    if int(np.ptp(pixeles)) < 13:
        raise PlacaNoAdmitida('La imagen no tiene contraste suficiente para estimar la edad ósea.')
    alto, ancho = pixeles.shape
    if min(alto, ancho) / max(alto, ancho) < 0.125:
        raise PlacaNoAdmitida('La proporción de la imagen no es compatible con el modelo.')
    return preparar_entrada(pixeles)


@lru_cache(maxsize=1)
def _modelo():
    from safetensors.torch import load_model
    from app.imagenes.infrastructure.modelo_edad_osea_ensamble import EnsambleEdadOsea

    with RUTA_PESOS.open('rb') as archivo:
        if file_digest(archivo, 'sha256').hexdigest() != HASH_PESOS:
            raise RuntimeError('Los pesos de edad ósea no coinciden con la revisión fijada.')

    modelo = EnsambleEdadOsea()
    load_model(modelo, str(RUTA_PESOS), strict=True)
    return modelo.eval()


def estimar_meses(archivo, sexo: str) -> float:
    import torch

    if sexo not in ('F', 'M'):
        raise ValueError('El modelo requiere sexo registrado F o M.')
    if not _turno.acquire(blocking=False):
        raise InferenciaOcupada('Hay otra estimación en curso. Vuelve a intentarlo en unos segundos.')
    try:
        entrada = _entrada(archivo)
        modelo = _modelo()
        with torch.inference_mode():
            femenino = torch.tensor([float(sexo == 'F')])
            meses = modelo(entrada, femenino).item()
        if not isfinite(meses) or not 0 <= meses <= 239:
            raise PlacaNoAdmitida('El modelo no pudo dar una estimación dentro del rango evaluable.')
        return meses
    finally:
        _turno.release()
