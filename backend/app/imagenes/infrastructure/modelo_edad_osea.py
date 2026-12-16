"""Capas que reproducen el contrato de los pesos Thyrops."""

import torch
from torch import nn
from torch.nn import functional as F


class Piramide(nn.Module):
    def __init__(self):
        super().__init__()
        for nivel, canales in enumerate((128, 256, 512, 1024), start=2):
            self.add_module(f'lateral_p{nivel}', nn.Conv2d(canales, 256, 1))
            if nivel < 5:
                self.add_module(f'smooth_p{nivel}', nn.Conv2d(256, 256, 3, padding=1))
        self.channel_reduction = nn.Conv2d(1024, 256, 1)

    def forward(self, rasgos):
        niveles = []
        for nivel in range(5, 1, -1):
            lateral = self.get_submodule(f'lateral_p{nivel}')(rasgos[nivel - 2])
            if niveles:
                superior = F.interpolate(niveles[-1], size=lateral.shape[-2:], mode='nearest')
                lateral = self.get_submodule(f'smooth_p{nivel}')(lateral + superior)
            niveles.append(lateral)
        resolucion = niveles[0].shape[-2:]
        agregado = torch.cat([F.adaptive_avg_pool2d(x, resolucion) for x in reversed(niveles)], dim=1)
        return self.channel_reduction(agregado).mean(dim=(-2, -1))


class CondicionSexo(nn.Module):
    def __init__(self):
        super().__init__()
        self.fc = nn.Linear(1, 512)

    def forward(self, rasgos, sexo):
        escala, desplazamiento = self.fc(sexo).chunk(2, dim=-1)
        return rasgos * (1 + escala) + desplazamiento
