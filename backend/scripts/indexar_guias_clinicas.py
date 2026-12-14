"""Indexa explícitamente los PDFs locales incluidos y autorizados en su manifiesto."""
import argparse
import asyncio
import json
from pathlib import Path

from app.config.database import SessionLocal, engine
from app.config.settings import settings
from app.consultas.infrastructure.persistence.repositorio_guias import RepositorioGuiasClinicas
from app.consultas.infrastructure.rag.corpus_pdf import cargar_guias


BASE = Path(__file__).resolve().parents[1]


async def ejecutar(carpeta: Path) -> dict:
    corpus = cargar_guias(carpeta)
    total_fragmentos = sum(len(fragmentos) for _, fragmentos in corpus)
    manifiesto = json.loads((carpeta / 'manifest.json').read_text(encoding='utf-8'))
    desactivadas = [
        fuente['id'] for fuente in manifiesto['fuentes']
        if isinstance(fuente, dict) and fuente.get('indexable') is False
        and isinstance(fuente.get('id'), str)
    ]
    try:
        async with SessionLocal.begin() as session:
            repositorio = RepositorioGuiasClinicas(session)
            for fuente_id in desactivadas:
                await repositorio.desactivar(fuente_id)
            for documento, fragmentos in corpus:
                await repositorio.indexar(documento, fragmentos)
    finally:
        await engine.dispose()
    return {'estado': 'indexado', 'documentos': len(corpus), 'fragmentos': total_fragmentos}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        '--carpeta', type=Path,
        default=(BASE / settings.clinical_guides_dir).resolve(),
    )
    args = parser.parse_args()
    resultado = asyncio.run(ejecutar(args.carpeta))
    print(f"Guías locales indexadas: {resultado['documentos']} documentos, "
          f"{resultado['fragmentos']} fragmentos.")


if __name__ == '__main__':
    main()
