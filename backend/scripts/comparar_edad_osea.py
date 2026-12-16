"""Compara modelos locales en las 200 placas reservadas del desafío RSNA.

Los recursos viven en .datasets/edad-osea y .models/edad-osea, fuera de Git.
Uso: python -m scripts.comparar_edad_osea seleccion --device cuda
     python -m scripts.comparar_edad_osea confirmacion --device cuda
"""

import argparse
import csv
import json
import random
from collections import defaultdict
from hashlib import file_digest
from pathlib import Path
from time import perf_counter

from scripts.edad_osea import _estadisticas

RAIZ = Path(__file__).resolve().parents[1]
DATOS = RAIZ / '.datasets/edad-osea'


def particiones():
    fuente = list(csv.DictReader((DATOS / 'originales/rsna-test.csv').open()))
    comprobacion = {f['Case ID']: f for f in csv.DictReader(
        (DATOS / 'originales/rsna-test-confirmacion.csv').open())}
    entrenamiento = {f['pid'] for f in csv.DictReader((DATOS / 'originales/ianpan-splits.csv').open())}
    assert len(fuente) == 200
    grupos = defaultdict(list)
    for fila in fuente:
        identidad = fila['patient_ID']
        assert identidad not in entrenamiento
        assert float(fila['bone_age']) == float(comprobacion[identidad]['Ground truth bone age (months)'])
        assert fila['sex'] == comprobacion[identidad]['Sex']
        grupos[fila['sex'], min(int(float(fila['bone_age']) // 60), 3)].append(fila)
    rng = random.Random(1701)
    seleccion = []
    for grupo in sorted(grupos):
        rng.shuffle(grupos[grupo])
        seleccion.extend(grupos[grupo][:5])
    ids = {f['image_ID'] for f in seleccion}
    confirmacion = [f for f in fuente if f['image_ID'] not in ids]
    plan = {'semilla': 1701, 'seleccion': seleccion, 'confirmacion': confirmacion,
            'candidatos': ['thyrops', 'medilab', 'ianpan-sin-histograma', 'ianpan-histograma'],
            'regla': 'Elegir menor MAE en selección, confirmar todos los candidatos sin ajustes.'}
    ruta = DATOS / 'plan-reservado.json'
    if ruta.exists():
        assert json.loads(ruta.read_text()) == plan
    else:
        ruta.write_text(json.dumps(plan, indent=2))
    return plan


def medilab():
    """Reproduce el contrato publicado, incluida su doble división por 255."""
    import numpy as np
    import timm
    import torch
    from PIL import Image
    from torch import nn

    ruta = RAIZ / '.models/edad-osea/medilab/model.ckpt'
    with ruta.open('rb') as archivo:
        assert file_digest(archivo, 'sha256').hexdigest() == 'bd2412c29d3dc0bad5d331e7299dcd30752356a0034f97ad4569c10a436c69cf'
    checkpoint = torch.load(ruta, map_location='cpu', weights_only=True)
    modelo = nn.Module()
    modelo.backbone = timm.create_model('convnext_tiny.fb_in22k', pretrained=False, in_chans=1, num_classes=0)
    modelo.head = nn.Module()
    modelo.head.sex_embedding = nn.Embedding(2, 32)
    modelo.head.dense = nn.Sequential(nn.Linear(800, 256), nn.BatchNorm1d(256), nn.ReLU(), nn.Dropout(0.2))
    modelo.head.age_head = nn.Linear(256, 1)
    modelo.head.sex_head = nn.Linear(256, 2)
    modelo.load_state_dict({k: v for k, v in checkpoint['state_dict'].items()
                           if not k.startswith('criterion.')}, strict=True)
    modelo.eval()

    def predecir(archivo, sexo):
        with Image.open(archivo) as imagen:
            pixeles = np.array(imagen.convert('L').resize((512, 512), Image.Resampling.LANCZOS), dtype=np.float32)
        entrada = torch.from_numpy((pixeles / 255 / 255 - 0.2019) / 0.1732)[None, None]
        with torch.inference_mode():
            rasgos = modelo.backbone(entrada)
            sexo_t = modelo.head.sex_embedding(torch.tensor([int(sexo == 'M')]))
            salida = modelo.head.age_head(modelo.head.dense(torch.cat((rasgos, sexo_t), dim=1))).item()
        return salida * 41.2 + 127.3
    return predecir


def predictores(dispositivo):
    import cv2
    import torch
    from safetensors.torch import load_model

    from app.imagenes.infrastructure import edad_osea_thyrops as edad_osea
    from app.imagenes.infrastructure.modelo_edad_osea_ensamble import EnsambleEdadOsea, preparar_entrada

    pesos = RAIZ / '.models/edad-osea/ianpan/model.safetensors'
    with pesos.open('rb') as archivo:
        assert file_digest(archivo, 'sha256').hexdigest() == '2ac6cd24258802e23a9233f824f4670de4aece4523681511a03d0841a06cc2fc'
    ensamble = EnsambleEdadOsea()
    load_model(ensamble, str(pesos), strict=True)
    ensamble.eval().to(dispositivo)
    referencia = cv2.imread(str(pesos.parent / 'ref_img.png'), 0)

    def ianpan(archivo, sexo, histograma):
        pixeles = cv2.imread(str(archivo), 0)
        entrada = preparar_entrada(pixeles, referencia if histograma else None).to(dispositivo)
        femenino = torch.tensor([float(sexo == 'F')], device=dispositivo)
        with torch.inference_mode():
            return ensamble(entrada, femenino).item()

    thyrops = edad_osea._modelo().to(dispositivo)

    def original(archivo, sexo):
        entrada = edad_osea._entrada(archivo).to(dispositivo)
        condicion = torch.tensor([[float(sexo == 'M')]], device=dispositivo)
        with torch.inference_mode():
            rasgos = thyrops.fpn(thyrops.backbone(entrada))
            return 12 * thyrops.regression_head(thyrops.film(rasgos, condicion)).item()

    return {'thyrops': original, 'medilab': medilab(),
            'ianpan-sin-histograma': lambda a, s: ianpan(a, s, False),
            'ianpan-histograma': lambda a, s: ianpan(a, s, True)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('fase', choices=('seleccion', 'confirmacion'))
    parser.add_argument('--device', choices=('cpu', 'cuda'), default='cpu')
    args = parser.parse_args()
    import torch

    torch.set_num_threads(4)
    plan = particiones()
    if args.fase == 'confirmacion':
        seleccion = json.loads((DATOS / 'reservado-seleccion.json').read_text())
        ganador = min(seleccion, key=lambda k: seleccion[k]['global']['mae_meses'])
        decision = {'ganador': ganador, 'criterio': 'MAE mínimo en 39 casos de selección antes de evaluar confirmación',
                    'ajustes_posteriores': False}
        ruta = DATOS / 'decision-modelo.json'
        if ruta.exists():
            assert json.loads(ruta.read_text()) == decision
        else:
            ruta.write_text(json.dumps(decision, indent=2))
    salidas = {}
    for nombre, predecir in predictores(args.device).items():
        filas = []
        for i, fila in enumerate(plan[args.fase]):
            inicio = perf_counter()
            edad = predecir(DATOS / 'rsna-test' / fila['image_ID'], fila['sex'])
            filas.append({'id': fila['image_ID'], 'sexo': fila['sex'], 'referencia_meses': float(fila['bone_age']),
                          'estimacion_meses': edad, 'error_meses': edad - float(fila['bone_age']),
                          'segundos': perf_counter() - inicio})
            if i % 20 == 0:
                print(nombre, i + 1, len(plan[args.fase]), flush=True)
        salidas[nombre] = {'global': _estadisticas(filas), 'casos': filas}
        (DATOS / f'reservado-{args.fase}.json').write_text(json.dumps(salidas, indent=2))
        print(nombre, salidas[nombre]['global'], flush=True)


if __name__ == '__main__':
    main()
