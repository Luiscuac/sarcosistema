"""Inferencia local del modelo experimental Thyrops, sin descargas en ejecución."""

from functools import lru_cache
from hashlib import file_digest
from math import isfinite
from pathlib import Path
from threading import Lock

REVISION = '4b859255abc5f81e96e2f8a0e858b9d93aaf23be'
MODELO = f'Thyrops RSNA · {REVISION[:7]}'
HASH_PESOS = '249a2cd29b2d42e81916085b602676e2d0cfee229bb0d26e53411070841e4aa7'
URL_PESOS = f'https://huggingface.co/karimii0214/Thyrops_ConvNext-base_RSNA/resolve/{REVISION}/model.safetensors'
RUTA_PESOS = Path(__file__).resolve().parents[3] / '.models' / 'edad-osea' / 'model.safetensors'
_turno = Lock()


class PlacaNoAdmitida(ValueError):
    pass


class InferenciaOcupada(RuntimeError):
    pass


def _entrada(archivo):
    import numpy as np
    import torch
    from PIL import Image, UnidentifiedImageError

    try:
        with Image.open(archivo) as imagen:
            if (imagen.format not in {'PNG', 'JPEG'} or imagen.mode not in {'L', 'RGB', 'P'}
                    or min(imagen.size) < 128 or imagen.width * imagen.height > 25_000_000):
                raise PlacaNoAdmitida('Usa una placa PNG o JPEG de 8 bits y de hasta 25 megapíxeles.')
            pixeles = np.asarray(imagen.convert('L'), dtype=np.float32)
    except (OSError, UnidentifiedImageError, Image.DecompressionBombError) as error:
        raise PlacaNoAdmitida('No se pudo leer la radiografía.') from error
    ventana = np.clip((pixeles * (4000 / 255) + 400) / 2000, 0, 1)
    if float(np.ptp(ventana)) < 0.05:
        raise PlacaNoAdmitida('La imagen no tiene contraste suficiente para estimar la edad ósea.')
    alto, ancho = ventana.shape
    escala = 1024 / max(alto, ancho)
    ancho, alto = int(ancho * escala), int(alto * escala)
    if min(ancho, alto) < 128:
        raise PlacaNoAdmitida('La proporción de la imagen no es compatible con el modelo.')
    contenido = Image.fromarray(ventana).resize((ancho, alto), Image.Resampling.BILINEAR)
    entrada = np.full((1024, 1024), 0.523483, dtype=np.float32)
    x, y = (1024 - ancho) // 2, (1024 - alto) // 2
    entrada[y:y + alto, x:x + ancho] = contenido
    return torch.from_numpy((entrada - 0.523483) / 0.284501)[None, None]


@lru_cache(maxsize=1)
def _modelo():
    import timm
    from safetensors.torch import load_model
    from torch import nn

    from app.imagenes.infrastructure.modelo_edad_osea import Piramide, CondicionSexo

    with RUTA_PESOS.open('rb') as archivo:
        if file_digest(archivo, 'sha256').hexdigest() != HASH_PESOS:
            raise RuntimeError('Los pesos de edad ósea no coinciden con la revisión fijada.')

    modelo = nn.Module()
    modelo.backbone = timm.create_model('convnextv2_base', pretrained=False, in_chans=1, features_only=True)
    modelo.fpn = Piramide()
    modelo.film = CondicionSexo()
    modelo.regression_head = nn.Linear(256, 1)
    # Estas salidas auxiliares se declaran para comprobar el artefacto completo.
    modelo.ordinal_head = nn.Linear(256, 20)
    modelo.aux_tw3_heads = nn.ModuleList(nn.Linear(256, 9) for _ in range(13))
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
            rasgos = modelo.fpn(modelo.backbone(entrada))
            condicion = torch.tensor([[float(sexo == 'M')]])
            meses = 12 * modelo.regression_head(modelo.film(rasgos, condicion)).item()
        if not isfinite(meses) or not 0 <= meses <= 216:
            raise PlacaNoAdmitida('El modelo no pudo dar una estimación dentro del rango evaluable.')
        return meses
    finally:
        _turno.release()
