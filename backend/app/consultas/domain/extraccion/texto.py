"""Normalizaci?n, citas y comprobaciones textuales de las propuestas."""
import re
import unicodedata
from difflib import SequenceMatcher

from .reglas import (
    CAMPOS_CON_NEGACION,
    DIAGNOSTICOS,
    DUDA,
    DUDA_EN_VALOR,
    EQUIVALENCIAS_DICTADAS,
    MAX_PALABRAS_CITA,
    MIN_PALABRAS_NUEVAS,
    NEGACION,
    NEGACION_EN_VALOR,
    NUMEROS_EN_PALABRAS,
    PALABRAS_DE_REDACCION,
    SIMILITUD_MINIMA_CITA,
    TERMINOS_SENSIBLES,
)


def normalizar(texto: str) -> str:
    """Minúsculas, sin tildes, espacios simples y sin puntuación en los bordes."""
    sin_tildes = unicodedata.normalize('NFD', str(texto).lower())
    sin_tildes = ''.join(letra for letra in sin_tildes if unicodedata.category(letra) != 'Mn')
    return ' '.join(sin_tildes.split()).strip(' .,;:¡!¿?"\'«»')


def _palabras(texto: str) -> list[tuple[str, int, int]]:
    return [(normalizar(m.group()), m.start(), m.end()) for m in re.finditer(r'\w+', texto)]


def ubicar_cita(evidencia: str, transcripcion: str) -> str | None:
    """Devuelve el fragmento real del dictado que corresponde a la cita del modelo.

    Los modelos pequeños a veces copian la cita con pequeñas variaciones o unen frases
    que no estaban seguidas. Se busca el fragmento más parecido (o cada frase por
    separado) y se muestra al médico el texto real, nunca el reescrito por el modelo.
    """
    completa = _ubicar_fragmento(evidencia, transcripcion)
    if completa is not None:
        return completa
    frases = [frase for frase in re.split(r'(?<!\d)[.;](?!\d)', evidencia) if len(_palabras(frase)) >= 2]
    if len(frases) < 2:
        return None
    ubicadas = [_ubicar_fragmento(frase, transcripcion) for frase in frases]
    return ' … '.join(ubicadas) if None not in ubicadas else None


def _ubicar_fragmento(evidencia: str, transcripcion: str) -> str | None:
    """Fragmento continuo del dictado que coincide al menos en un 75 % con la cita."""
    cita = [palabra for palabra, _, _ in _palabras(evidencia)]
    dictado = _palabras(transcripcion)
    if not cita or len(cita) > MAX_PALABRAS_CITA or not dictado:
        return None
    mejor, rango = 0.0, None
    for largo in range(max(1, len(cita) - 3), len(cita) + 4):
        for inicio in range(len(dictado) - largo + 1):
            ventana = [palabra for palabra, _, _ in dictado[inicio:inicio + largo]]
            similitud = 1.0 if ventana == cita else SequenceMatcher(None, cita, ventana, autojunk=False).ratio()
            if similitud > mejor:
                mejor, rango = similitud, (inicio, inicio + largo)
        if mejor == 1.0:
            break
    if mejor < SIMILITUD_MINIMA_CITA:
        return None
    inicio, fin = dictado[rango[0]][1], dictado[rango[1] - 1][2]
    # Conserva los signos de pregunta/exclamación: indican que no es una afirmación.
    while inicio > 0 and transcripcion[inicio - 1] in '¿¡':
        inicio -= 1
    while fin < len(transcripcion) and transcripcion[fin] in '?!':
        fin += 1
    return transcripcion[inicio:fin]


def numeros_en(texto: str) -> set[float]:
    """Cifras escritas o en palabras simples ("tres", "quinientos") presentes en el texto."""
    normal = normalizar(texto)
    cifras = set()
    for numero in re.findall(r'\d+(?:[.,]\d+)?', normal):
        cifras.add(float(numero.replace(',', '.')))
        if ',' in numero or '.' in numero:
            cifras.update(float(parte) for parte in re.split(r'[.,]', numero))
    cifras.update(float(valor) for palabra, valor in NUMEROS_EN_PALABRAS.items()
                  if re.search(rf'\b{palabra}\b', normal))
    return cifras


def _alertas_texto(campo: str, valor: str, evidencia: str) -> list[str]:
    """Lo que el modelo agregó o perdió respecto de lo dictado y conviene verificar."""
    valor_normal, evidencia_normal = normalizar(valor), normalizar(evidencia)
    alertas = []
    cifras_nuevas = sorted(numeros_en(valor) - numeros_en(evidencia))
    if cifras_nuevas:
        alertas.append('Incluye cifras que no se dictaron: ' + ', '.join(f'{n:g}' for n in cifras_nuevas) + '.')
    terminos_nuevos = [
        termino for termino, patron in TERMINOS_SENSIBLES.items()
        if re.search(patron, valor_normal)
        and not re.search(EQUIVALENCIAS_DICTADAS.get(termino, patron), evidencia_normal)
    ]
    if terminos_nuevos:
        alertas.append('Agrega vía, unidad o forma no dictada: ' + ', '.join(terminos_nuevos) + '.')
    if campo in CAMPOS_CON_NEGACION and NEGACION.search(evidencia_normal) and not NEGACION_EN_VALOR.search(valor_normal):
        alertas.append('La frase dictada tiene una negación; confirma que el valor la conserva.')
    if NEGACION_EN_VALOR.search(valor_normal) and not NEGACION.search(evidencia_normal):
        alertas.append('Agrega una negación que no se dictó; verifícala.')
    if campo in DIAGNOSTICOS and DUDA.search(evidencia_normal) and not DUDA_EN_VALOR.search(valor_normal):
        alertas.append('El médico expresó duda; indica si es presuntivo.')
    erratas = _posibles_erratas(valor, evidencia)
    if erratas:
        alertas.append('Posible error de escritura: ' + ', '.join(erratas) + '.')
    nuevas = _palabras_no_dictadas(valor, evidencia)
    if len(nuevas) >= MIN_PALABRAS_NUEVAS and len(nuevas) * 2 > len(_palabras_de_contenido(valor)):
        alertas.append('Contiene palabras que no se dictaron (' + ', '.join(nuevas) + '); verifica que no se haya inventado.')
    return alertas


def _palabras_de_contenido(texto: str) -> list[str]:
    return [palabra for palabra, _, _ in _palabras(texto) if len(palabra) >= 4 and not palabra.isdigit()]


def _palabras_no_dictadas(valor: str, evidencia: str) -> list[str]:
    dictadas = set(_palabras_de_contenido(evidencia))
    return [palabra for palabra in dict.fromkeys(_palabras_de_contenido(valor))
            if palabra not in dictadas and palabra not in PALABRAS_DE_REDACCION]


def _posibles_erratas(valor: str, evidencia: str) -> list[str]:
    """Palabras del valor que parecen una dictada mal escrita ("Sero" por "suero")."""
    dictadas = {palabra for palabra, _, _ in _palabras(evidencia) if len(palabra) >= 4}
    erratas = []
    for palabra in dict.fromkeys(_palabras_de_contenido(valor)):
        if palabra in dictadas or palabra in PALABRAS_DE_REDACCION:
            continue
        parecida = next((dictada for dictada in dictadas if _a_una_letra(palabra, dictada)), None)
        if parecida:
            erratas.append(f'«{palabra}» (dictado: «{parecida}»)')
    return erratas


def _a_una_letra(a: str, b: str) -> bool:
    """True si difieren en exactamente una letra (cambiada, sobrante o faltante), sin contar plurales."""
    if a == b or abs(len(a) - len(b)) > 1 or a.rstrip('s') == b.rstrip('s'):
        return False
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b)) == 1
    corta, larga = sorted((a, b), key=len)
    return any(larga[:i] + larga[i + 1:] == corta for i in range(len(larga)))


def formato_lista(valor: str) -> str:
    """'Dolor de garganta. Fiebre. Tos seca.' -> 'Dolor de garganta, fiebre, tos seca'.

    Solo cambia separadores entre elementos; no toca decimales ("38.5") ni siglas.
    """
    partes = [parte.strip() for parte in re.split(r'(?<!\d)[.;]\s+|(?<!\d)[.;]$', valor.strip()) if parte.strip()]

    def en_minuscula(parte: str) -> str:
        primera = parte.split()[0]
        return parte if primera.isupper() and len(primera) > 1 else parte[0].lower() + parte[1:]

    return ', '.join([partes[0], *map(en_minuscula, partes[1:])]) if partes else valor


def _quitar_presuntivo_injustificado(campo: str, valor: str, evidencia: str) -> str:
    """Quita "(presuntivo)" si el médico no expresó duda o el texto ya dice "sospecha"/"posible"."""
    if campo not in DIAGNOSTICOS:
        return valor
    sin_marca = re.sub(r'\s*\(presuntiv[oa]\)', '', valor, flags=re.I)
    if not DUDA.search(normalizar(evidencia)) or DUDA_EN_VALOR.search(normalizar(sin_marca)):
        return sin_marca
    return valor
