"""Prepara pesos locales verificados. Descarga únicamente con --descargar."""

import argparse
from hashlib import file_digest
import urllib.request

from app.imagenes.infrastructure.edad_osea import HASH_PESOS, REVISION, RUTA_PESOS as RUTA


def comprobar(ruta):
    with ruta.open('rb') as archivo:
        return file_digest(archivo, 'sha256').hexdigest() == HASH_PESOS


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--descargar', action='store_true')
    args = parser.parse_args()
    if RUTA.exists():
        if not comprobar(RUTA):
            raise SystemExit('Los pesos locales tienen un hash diferente. Revisa el archivo antes de reemplazarlo.')
        print('Modelo local verificado.')
        return
    if not args.descargar:
        raise SystemExit('Faltan los pesos. Usa --descargar para prepararlos.')
    url = f'https://huggingface.co/ianpan/bone-age/resolve/{REVISION}/model.safetensors'
    RUTA.parent.mkdir(parents=True, exist_ok=True)
    temporal = RUTA.with_suffix('.safetensors.part')
    with urllib.request.urlopen(url, timeout=180) as origen, temporal.open('wb') as destino:
        while bloque := origen.read(1024 * 1024):
            destino.write(bloque)
    if not comprobar(temporal):
        raise SystemExit('La descarga no coincide con el hash publicado.')
    temporal.replace(RUTA)
    print('Modelo descargado y verificado. Listo para inferencia local.')


if __name__ == '__main__':
    main()
