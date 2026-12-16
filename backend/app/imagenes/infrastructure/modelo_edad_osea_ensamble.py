"""Arquitectura del ensamble Ian Pan (Apache-2.0), revisión ac5c95d.

Contrato original https://huggingface.co/ianpan/bone-age.
La carga usa exclusivamente safetensors locales y pretrained=False.
"""

import torch
from torch import nn
from torch.nn import functional as F
import timm


class GeM(nn.Module):
    def __init__(self):
        super().__init__()
        self.p = nn.Parameter(torch.ones(1) * 3)

    def forward(self, x):
        return F.adaptive_avg_pool2d(x.clamp(min=1e-6).pow(self.p), 1).pow(1 / self.p).flatten(1)


class ModeloEdadOsea(nn.Module):
    def __init__(self):
        super().__init__()
        self.backbone = timm.create_model(
            'convnextv2_tiny', pretrained=False, num_classes=0, global_pool='', in_chans=2,
        )
        self.pooling = GeM()
        self.dropout = nn.Dropout(0.1)
        self.linear = nn.Linear(768, 240)

    def forward(self, placa, femenino):
        sexo = femenino[:, None, None, None].expand_as(placa) * 255
        entrada = (torch.cat((placa, sexo), dim=1) / 255 - 0.5) * 2
        logits = self.linear(self.pooling(self.backbone(entrada)))
        meses = torch.arange(240, device=placa.device)
        return (logits.softmax(1) * meses).sum(1)


class EnsambleEdadOsea(nn.Module):
    def __init__(self):
        super().__init__()
        self.net0 = ModeloEdadOsea()
        self.net1 = ModeloEdadOsea()
        self.net2 = ModeloEdadOsea()

    def forward(self, placa, femenino):
        return torch.stack([self.net0(placa, femenino), self.net1(placa, femenino),
                            self.net2(placa, femenino)]).mean(0)


def preparar_entrada(pixeles, referencia=None):
    """LongestMaxSize + padding centrado negro, como el contrato Albumentations."""
    import cv2
    import numpy as np
    if referencia is not None:
        from skimage.exposure import match_histograms
        pixeles = match_histograms(pixeles, referencia)
    alto, ancho = pixeles.shape
    escala = 512 / max(alto, ancho)
    nuevo_alto, nuevo_ancho = round(alto * escala), round(ancho * escala)
    redimensionada = cv2.resize(pixeles, (nuevo_ancho, nuevo_alto), interpolation=cv2.INTER_LINEAR)
    arriba, izquierda = (512 - nuevo_alto) // 2, (512 - nuevo_ancho) // 2
    entrada = np.zeros((512, 512), dtype=redimensionada.dtype)
    entrada[arriba:arriba + nuevo_alto, izquierda:izquierda + nuevo_ancho] = redimensionada
    return torch.from_numpy(entrada.astype(np.float32))[None, None]
