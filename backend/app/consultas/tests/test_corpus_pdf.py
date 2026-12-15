import hashlib
import json
import sys
from types import SimpleNamespace

from app.consultas.infrastructure.rag.corpus_pdf import cargar_guias


def test_cargar_guias_omite_solo_paginas_declaradas(tmp_path, monkeypatch):
    carpeta = tmp_path / 'guias'
    carpeta.mkdir()
    pdf = carpeta / 'guia.pdf'
    pdf.write_bytes(b'pdf ficticio')
    sha256 = hashlib.sha256(pdf.read_bytes()).hexdigest()

    class Pagina:
        def __init__(self, texto):
            self.texto = texto

        def extract_text(self):
            return self.texto

    class Lector:
        is_encrypted = False
        pages = [Pagina('a' * 300), Pagina('x' * 100_001), Pagina('b' * 300)]

        def __init__(self, ruta, strict):
            pass

    monkeypatch.setitem(sys.modules, 'pypdf', SimpleNamespace(PdfReader=Lector))
    (carpeta / 'manifest.json').write_text(json.dumps({
        'fuentes': [{
            'id': 'guia-prueba', 'archivo': pdf.name, 'titulo': 'Guía ficticia',
            'fuente_url': 'https://example.test/guia.pdf', 'licencia': 'CC BY-NC-SA 3.0 IGO',
            'version': '2026', 'sha256': sha256, 'indexable': True,
            'paginas_excluidas': [2],
        }],
    }), encoding='utf-8')

    [(documento, fragmentos)] = cargar_guias(carpeta)

    assert documento['id'] == f"guia-prueba:{sha256[:16]}:omit-2"
    assert documento['titulo'] == 'Guía ficticia [indexación parcial; páginas excluidas: 2]'
    assert documento['contenido'] == f"{'a' * 300}\n\n{'b' * 300}"
    assert {fragmento['pagina'] for fragmento in fragmentos} == {1, 3}
    assert all(fragmento['id'].startswith(f"{documento['id']}:") for fragmento in fragmentos)
