"""Lectura y validaci?n determinista de signos vitales dictados."""
import math
import re

from .modelos import Sugerencia
from .reglas import (
    APROXIMADO,
    CIFRA,
    CONTEXTO_NO_ACTUAL,
    CORRECCION,
    ETIQUETAS_VITALES,
    NOMBRES_CAMPOS,
    NUMEROS_EN_PALABRAS,
    NUMERICOS,
    PATRON_PRESION,
    PATRON_TALLA_EN_METROS,
    PATRON_TEMPERATURA_INVERTIDA,
    RANGOS,
    TODAS_LAS_ETIQUETAS,
)
from .texto import normalizar, numeros_en


def _palabras_a_numero(texto: str) -> float | None:
    """'setenta y cinco' -> 75, '96' -> 96, '37,5' -> 37.5."""
    texto = normalizar(texto)
    if re.fullmatch(r'\d+(?:[.,]\d+)?', texto):
        return float(texto.replace(',', '.'))
    partes = [NUMEROS_EN_PALABRAS.get(parte) for parte in texto.split() if parte != 'y']
    return float(sum(partes)) if partes and None not in partes else None


def _frase_de(transcripcion: str, inicio: int) -> str:
    """Texto desde el inicio de la frase hasta la posición dada (para leer su contexto)."""
    corte = max(transcripcion.rfind(signo, 0, inicio) for signo in '.;\n')
    return transcripcion[corte + 1:inicio]


def signos_vitales_dictados(transcripcion: str) -> list[Sugerencia]:
    """Signos vitales dichos explícitamente, como respaldo si el modelo los omite.

    Solo usa cifras literales del dictado. Si un signo se dicta con valores distintos
    sin corrección explícita, o se refiere a otro momento ("bajó de peso 3 kilos"),
    se marca ambiguo en lugar de proponerlo como medición actual.
    """
    hallados: dict[str, list[tuple[float, str, bool]]] = {}

    def agregar(campo, valor, coincidencia, evidencia=None):
        if valor is None:
            return
        evidencia = (evidencia or coincidencia.group()).strip(' ,;')
        contexto = _frase_de(transcripcion, coincidencia.start()) + evidencia
        hallados.setdefault(campo, []).append((valor, evidencia, bool(CONTEXTO_NO_ACTUAL.search(contexto))))

    def talla_en_palabras(texto_cm):
        centimetros = _palabras_a_numero(texto_cm)
        if centimetros is None:  # "un metro setenta y pesa…": se ignora lo que sigue
            centimetros = _palabras_a_numero(texto_cm.split()[0])
        return 100 + centimetros if centimetros is not None else None

    for coincidencia in PATRON_PRESION.finditer(transcripcion):
        agregar('presion_sistolica', _palabras_a_numero(coincidencia['alta']), coincidencia)
        agregar('presion_diastolica', _palabras_a_numero(coincidencia['baja']), coincidencia)
    for coincidencia in PATRON_TEMPERATURA_INVERTIDA.finditer(transcripcion):
        agregar('temperatura_c', _palabras_a_numero(coincidencia['valor']), coincidencia)
    for coincidencia in PATRON_TALLA_EN_METROS.finditer(transcripcion):
        agregar('talla_cm', talla_en_palabras(coincidencia['cm']), coincidencia)
    for campo, etiqueta in ETIQUETAS_VITALES.items():
        if campo in hallados:
            continue
        # La frase termina en punto, salvo puntos suspensivos ("39... perdón, 37") y decimales ("37.2").
        frase = r'(?:\.{2,}|[^.;\n]|(?<=\d)\.(?=\d))*'
        for coincidencia in re.finditer(rf'\b(?:{etiqueta})\b(?P<resto>{frase})', transcripcion, re.I):
            resto = re.split(rf'\b(?:{TODAS_LAS_ETIQUETAS})\b', coincidencia['resto'], maxsplit=1, flags=re.I)[0]
            cifras = re.findall(CIFRA, resto)
            if not cifras:
                continue
            corregido = CORRECCION.search(resto)
            valor = float((cifras[-1] if corregido else cifras[0]).replace(',', '.'))
            if campo == 'talla_cm' and valor < 3:
                valor = round(valor * 100)
            evidencia = transcripcion[coincidencia.start():coincidencia.start('resto') + len(resto)]
            agregar(campo, valor, coincidencia, evidencia)

    propuestas = []
    for campo, lecturas in hallados.items():
        valor, evidencia, _ = lecturas[0]
        dudoso = len({lectura[0] for lectura in lecturas}) > 1 or any(lectura[2] for lectura in lecturas)
        propuestas.append(Sugerencia(campo=campo, valor=valor, evidencia=evidencia, ambiguo=dudoso))
    return propuestas


def _numero_respaldado(campo: str, valor: float, evidencia: str) -> bool:
    cifras = numeros_en(evidencia)
    if valor in cifras:
        return True
    if campo == 'talla_cm':
        # "1.75 m" -> 175; "un metro setenta" -> 170.
        return round(valor / 100, 2) in cifras or ('metro' in normalizar(evidencia) and valor - 100 in cifras)
    if campo == 'temperatura_c' and valor % 1 == 0.5:
        return math.floor(valor) in cifras and re.search(r'\by medio\b', normalizar(evidencia)) is not None
    return False


def _revisar_numerico(item: Sugerencia) -> tuple[Sugerencia | None, str | None]:
    valor = item.valor
    if isinstance(valor, str):
        try:
            valor = float(valor.replace(',', '.'))
        except ValueError:
            return None, f'{NOMBRES_CAMPOS[item.campo]}: el valor no es un número; introdúcelo manualmente.'
    minimo, maximo = RANGOS[item.campo]
    if not math.isfinite(valor) or not minimo <= valor <= maximo:
        return None, f'{NOMBRES_CAMPOS[item.campo]}: valor fuera de un rango posible; introdúcelo manualmente.'
    valor = int(valor) if float(valor).is_integer() else float(valor)
    ambiguo, alertas = item.ambiguo, list(item.alertas)
    if not _numero_respaldado(item.campo, valor, item.evidencia):
        ambiguo = True
        alertas.append('El número no aparece tal cual en lo dictado; escríbelo manualmente.')
    if APROXIMADO.search(normalizar(item.evidencia)):
        ambiguo = True
        alertas.append('La medición se dictó como aproximada.')
    if item.campo == 'temperatura_c' and re.search(r'fahrenheit|\b°?f\b', normalizar(item.evidencia)):
        ambiguo = True
        alertas.append('La temperatura se dictó en Fahrenheit.')
    return item.model_copy(update={'valor': valor, 'ambiguo': ambiguo, 'alertas': alertas}), None


def _contrastar_con_dictado(item: Sugerencia, dictados: dict[str, Sugerencia]) -> Sugerencia:
    """Un signo vital del modelo que no coincide con lo leído literalmente del dictado.

    Si el médico se corrigió ("39, perdón, 37"), vale la lectura literal corregida.
    Si solo difieren, el dato queda ambiguo para que el médico lo confirme.
    """
    leido = dictados.get(item.campo)
    if item.campo not in NUMERICOS or leido is None:
        return item
    try:
        valor = float(str(item.valor).replace(',', '.'))
    except ValueError:
        return item
    if valor == leido.valor:
        return item
    if CORRECCION.search(leido.evidencia):
        return leido
    aviso = f'Lo dictado parece indicar {leido.valor:g}; confírmalo.'
    return item.model_copy(update={'ambiguo': True, 'alertas': [*item.alertas, aviso]})
