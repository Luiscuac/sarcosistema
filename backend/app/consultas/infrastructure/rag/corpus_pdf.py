"""Lectura segura de un manifiesto y PDFs locales autorizados para indexación."""
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlsplit


MAX_BYTES = 30 * 1024 * 1024
MAX_PAGES = 800
TAMANO_FRAGMENTO = 1400
SOLAPE_FRAGMENTO = 180


def cargar_guias(carpeta: Path) -> list[tuple[dict, list[dict]]]:
    carpeta = carpeta.resolve()
    manifiesto = carpeta / 'manifest.json'
    if not manifiesto.is_file():
        raise ValueError('Falta manifest.json con origen, licencia y SHA-256 de cada PDF.')
    datos = json.loads(manifiesto.read_text(encoding='utf-8'))
    fuentes = datos.get('fuentes')
    if not isinstance(fuentes, list):
        raise ValueError('El manifiesto de guías no contiene una lista de fuentes.')

    corpus = []
    ids = set()
    for fuente in fuentes:
        if not isinstance(fuente, dict):
            raise ValueError('Entrada de fuente invÃ¡lida en manifest.json.')
        fuente_id = fuente.get('id')
        if fuente_id in ids:
            raise ValueError('El manifiesto repite un identificador de fuente.')
        if isinstance(fuente_id, str):
            ids.add(fuente_id)
        if fuente.get('indexable') is not True:
            continue
        documento, fragmentos = _cargar_fuente(carpeta, fuente)
        corpus.append((documento, fragmentos))
    if not corpus:
        raise ValueError('No hay PDFs indexables; revisar permisos en manifest.json.')
    return corpus


def _cargar_fuente(carpeta: Path, fuente: dict) -> tuple[dict, list[dict]]:
    requeridos = ('id', 'archivo', 'titulo', 'fuente_url', 'licencia', 'version', 'sha256')
    if any(not isinstance(fuente.get(campo), str) or not fuente[campo].strip() for campo in requeridos):
        raise ValueError('Cada fuente indexable requiere id, archivo, título, URL, licencia, versión y SHA-256.')
    if not re.fullmatch(r'[a-z0-9][a-z0-9._-]{1,79}', fuente['id']):
        raise ValueError('Identificador de fuente no permitido.')
    if not re.fullmatch(r'[0-9a-f]{64}', fuente['sha256']):
        raise ValueError('SHA-256 de fuente inválido.')
    partes_url = urlsplit(fuente['fuente_url'])
    if partes_url.scheme != 'https' or not partes_url.hostname or partes_url.username or partes_url.password:
        raise ValueError('La referencia de origen debe ser una URL HTTPS válida.')
    ruta_declarada = carpeta / fuente['archivo']
    if ruta_declarada.is_symlink():
        raise ValueError('No se indexan enlaces simbÃ³licos de documentos.')
    ruta = ruta_declarada.resolve(strict=True)
    if not ruta.is_relative_to(carpeta) or ruta.suffix.casefold() != '.pdf':
        raise ValueError('La ruta debe ser un PDF regular dentro de la biblioteca local.')
    if ruta.stat().st_size > MAX_BYTES:
        raise ValueError('PDF excede el límite de 30 MiB.')
    with ruta.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    if digest != fuente['sha256']:
        raise ValueError('El hash del PDF no coincide con manifest.json.')

    try:
        from pypdf import PdfReader
    except ImportError:
        raise ValueError('Instala primero requirements-guias-locales.txt para leer PDFs.') from None
    lector = PdfReader(str(ruta), strict=True)
    if lector.is_encrypted:
        raise ValueError('No se indexan PDFs cifrados.')
    if not lector.pages or len(lector.pages) > MAX_PAGES:
        raise ValueError('Número de páginas vacío o superior a 800.')
    paginas_excluidas = _validar_paginas_excluidas(fuente, len(lector.pages))
    identificador_documento = f"{fuente['id']}:{fuente['sha256'][:16]}"
    if paginas_excluidas:
        identificador_documento += f":omit-{','.join(map(str, sorted(paginas_excluidas)))}"

    fragmentos = []
    paginas_texto = []
    paginas_vacias = 0
    for numero, pagina in enumerate(lector.pages, start=1):
        if numero in paginas_excluidas:
            continue
        texto = _normalizar_texto(pagina.extract_text() or '')
        if not texto:
            paginas_vacias += 1
            continue
        if len(texto) > 100_000:
            raise ValueError('Una página excede el límite de texto permitido.')
        paginas_texto.append(texto)
        for orden, fragmento in enumerate(_fragmentar(texto), start=1):
            fragmentos.append({
                'id': f"{identificador_documento}:{numero}:{orden}",
                'pagina': numero, 'orden': orden, 'texto': fragmento,
            })
    contenido = '\n\n'.join(paginas_texto)
    if len(contenido) < 500 or not fragmentos:
        raise ValueError('PDF sin texto extraíble suficiente; no se ejecuta OCR automáticamente.')
    if paginas_vacias > max(2, len(lector.pages) // 4):
        raise ValueError('Demasiadas páginas sin texto; PDF parcial o escaneado, no se indexó.')
    if len(contenido) > 5_000_000:
        raise ValueError('El texto extraído supera el límite local de 5 MB.')

    titulo = fuente['titulo'].strip()
    if paginas_excluidas:
        paginas = ', '.join(map(str, sorted(paginas_excluidas)))
        titulo += f" [indexación parcial; páginas excluidas: {paginas}]"
    documento = {
        'id': identificador_documento,
        'fuente_id': fuente['id'], 'titulo': titulo,
        'fuente_url': fuente['fuente_url'].strip(), 'licencia': fuente['licencia'].strip(),
        'version': fuente['version'].strip(), 'archivo': ruta.name,
        'sha256': fuente['sha256'], 'contenido': contenido,
    }
    return documento, fragmentos


def _validar_paginas_excluidas(fuente: dict, total_paginas: int) -> set[int]:
    paginas = fuente.get('paginas_excluidas', [])
    if not isinstance(paginas, list) or any(type(pagina) is not int for pagina in paginas):
        raise ValueError('paginas_excluidas debe ser una lista de números enteros.')
    if len(set(paginas)) != len(paginas):
        raise ValueError('paginas_excluidas contiene páginas duplicadas.')
    if any(pagina < 1 or pagina > total_paginas for pagina in paginas):
        raise ValueError('paginas_excluidas contiene una página fuera del PDF.')
    return set(paginas)


def _normalizar_texto(texto: str) -> str:
    texto = texto.replace('\x00', ' ')
    lineas = [' '.join(linea.split()) for linea in texto.splitlines()]
    return '\n'.join(linea for linea in lineas if linea)


def _fragmentar(texto: str) -> list[str]:
    fragmentos = []
    inicio = 0
    while inicio < len(texto):
        fin = min(inicio + TAMANO_FRAGMENTO, len(texto))
        if fin < len(texto):
            corte = max(texto.rfind('\n', inicio + TAMANO_FRAGMENTO // 2, fin),
                        texto.rfind(' ', inicio + TAMANO_FRAGMENTO // 2, fin))
            if corte > inicio:
                fin = corte
        fragmento = texto[inicio:fin].strip()
        if fragmento:
            fragmentos.append(fragmento)
        if fin >= len(texto):
            break
        inicio = max(fin - SOLAPE_FRAGMENTO, inicio + 1)
    return fragmentos
