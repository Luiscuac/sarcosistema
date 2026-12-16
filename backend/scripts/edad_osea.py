"""Predicción individual y evaluación reproducible con imágenes de investigación."""

import argparse
import csv
import io
import json
import random
from shutil import copyfileobj
from collections import defaultdict
from contextlib import ExitStack
from pathlib import Path
from statistics import mean, median
from math import sqrt
from tempfile import TemporaryFile
from time import perf_counter
from zipfile import ZipFile

from app.imagenes.infrastructure.edad_osea import MODELO, PlacaNoAdmitida, estimar_meses


def _estadisticas(filas):
    errores = [fila['error_meses'] for fila in filas if 'error_meses' in fila]
    salida = {'casos': len(filas), 'estimados': len(errores), 'rechazos': len(filas) - len(errores)}
    if errores:
        absolutos = sorted(map(abs, errores))
        salida.update({
            'mae_meses': round(mean(map(abs, errores)), 2),
            'mediana_error_meses': round(median(absolutos), 2),
            'max_error_meses': round(max(absolutos), 2),
            'rmse_meses': round(sqrt(mean(x * x for x in errores)), 2),
            'sesgo_meses': round(mean(errores), 2),
            'dentro_de_6_meses_pct': round(100 * mean(abs(x) <= 6 for x in errores), 1),
            'dentro_de_12_meses_pct': round(100 * mean(abs(x) <= 12 for x in errores), 1),
            'mediana_segundos': round(median(fila['segundos'] for fila in filas if 'segundos' in fila), 2),
        })
    return salida


def evaluar_rsna(ruta, limite, semilla, *, predecir=estimar_meses, modelo=MODELO, omitir=0):
    filas = []
    with ExitStack() as recursos:
        archivo = recursos.enter_context(ZipFile(ruta))
        fuentes = [archivo]
        for nombre in archivo.namelist():
            if nombre.lower().endswith('.zip') and not nombre.startswith('__MACOSX'):
                copia = recursos.enter_context(TemporaryFile(dir=ruta.parent))
                with archivo.open(nombre) as entrada:
                    copyfileobj(entrada, copia, length=1024 * 1024)
                fuentes.append(recursos.enter_context(ZipFile(copia)))
        imagenes = {Path(n).stem: (fuente, n) for fuente in fuentes for n in fuente.namelist()
                    if n.lower().endswith('.png') and not n.startswith('__MACOSX')}
        anotaciones, = [n for n in archivo.namelist()
                         if n.lower().endswith('.csv') and not n.startswith('__MACOSX')]
        with archivo.open(anotaciones) as entrada:
            grupos = defaultdict(list)
            for fila in csv.DictReader(io.TextIOWrapper(entrada, encoding='utf-8-sig')):
                datos = {k.strip().lower(): v.strip() for k, v in fila.items()}
                referencia = float(datos['bone age (months)'])
                categoria = datos['male'].lower()
                if categoria not in ('true', 'false', '0', '1'):
                    raise ValueError('Etiqueta de sexo RSNA desconocida.')
                sexo = 'M' if categoria in ('true', '1') else 'F'
                grupo = min(int(referencia // 60), 3)
                grupos[(sexo, grupo)].append((datos['image id'], referencia))

        rng = random.Random(semilla)
        for casos in grupos.values():
            casos.sort()
            rng.shuffle(casos)
        # Muestreo equilibrado por tramos de edad ósea y sexo registrado.
        muestra = []
        for i in range(max(map(len, grupos.values()))):
            for (sexo, tramo), casos in sorted(grupos.items()):
                if i < len(casos):
                    muestra.append((sexo, tramo, casos[i]))
        for sexo, tramo, (id_placa, referencia) in muestra[omitir:omitir + limite]:
            caso = {'id': id_placa, 'sexo': sexo, 'tramo': tramo, 'referencia_meses': referencia}
            try:
                inicio = perf_counter()
                fuente, nombre = imagenes[id_placa]
                estimacion = predecir(io.BytesIO(fuente.read(nombre)), sexo)
                caso.update(estimacion_meses=round(estimacion, 2),
                            error_meses=round(estimacion - referencia, 2),
                            segundos=round(perf_counter() - inicio, 2))
            except PlacaNoAdmitida as error:
                caso['rechazo'] = str(error)
            filas.append(caso)
            print(f'Procesadas {len(filas)}/{min(limite, len(muestra) - omitir)}', flush=True)
    return {
        'modelo': modelo, 'origen': 'Validación RSNA 2017', 'semilla': semilla,
        'muestra_solicitada': limite, 'omitir': omitir, 'muestra': len(filas),
        'nota': 'Evaluación exploratoria. No se verificó independencia frente al entrenamiento.',
        'global': _estadisticas(filas),
        'por_sexo': {s: _estadisticas([fila for fila in filas if fila['sexo'] == s]) for s in ('F', 'M')},
        'por_tramo_meses': {etiqueta: _estadisticas([fila for fila in filas if fila['tramo'] == i])
                            for i, etiqueta in enumerate(('0–59', '60–119', '120–179', '180+'))},
        'casos': filas,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='accion', required=True)
    predecir = sub.add_parser('predecir')
    predecir.add_argument('placa', type=Path)
    predecir.add_argument('--sexo', choices=('F', 'M'), required=True)
    evaluar = sub.add_parser('evaluar')
    evaluar.add_argument('zip_validacion', type=Path)
    evaluar.add_argument('--muestra', type=int, default=24)
    evaluar.add_argument('--semilla', type=int, default=71)
    evaluar.add_argument('--omitir', type=int, default=0)
    evaluar.add_argument('--salida', type=Path)
    args = parser.parse_args()

    import torch

    torch.set_num_threads(4)
    if args.accion == 'predecir':
        inicio = perf_counter()
        meses = estimar_meses(args.placa, args.sexo)
        resultado = {'modelo': MODELO, 'edad_osea_meses': round(meses, 2),
                     'segundos': round(perf_counter() - inicio, 2)}
    else:
        if args.muestra < 1 or args.omitir < 0:
            parser.error('--muestra debe ser positiva y --omitir no negativo')
        resultado = evaluar_rsna(args.zip_validacion, args.muestra, args.semilla, omitir=args.omitir)
        if args.salida:
            args.salida.write_text(json.dumps(resultado, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(resultado, indent=2))


if __name__ == '__main__':
    main()
