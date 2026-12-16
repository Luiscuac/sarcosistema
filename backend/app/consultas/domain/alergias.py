import re
import unicodedata


def normalizar_medicamento(nombre: str) -> str:
    texto = unicodedata.normalize('NFD', nombre.lower())
    return ' '.join(''.join(c for c in texto if not unicodedata.combining(c)).split())


def alergias_en_receta(alergias, medicamentos) -> list[str]:
    componentes = {
        normalizar_medicamento(componente)
        for medicamento in medicamentos
        for componente in [medicamento, *re.split(r'[+/]', medicamento)]
    }
    return [nombre for nombre in (alergias or []) if normalizar_medicamento(nombre) in componentes]
