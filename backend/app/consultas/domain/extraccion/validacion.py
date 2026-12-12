"""Orquestaci?n de las validaciones de propuestas cl?nicas."""
import re

from .modelos import PropuestaClinica, SalidaModelo, Sugerencia
from .reglas import (
    CAMPOS_LISTA,
    DIAGNOSTICOS,
    INCOMPRENSIBLE,
    MAX_VALOR,
    NOMBRES_CAMPOS,
    NUMERICOS,
    OTRO_PACIENTE,
)
from .signos_vitales import (
    _contrastar_con_dictado, _revisar_numerico, signos_vitales_dictados,
)
from .texto import (
    _alertas_texto, _quitar_presuntivo_injustificado, formato_lista, normalizar,
    ubicar_cita,
)


def _revisar_texto(item: Sugerencia) -> tuple[Sugerencia | None, str | None]:
    valor = ' '.join(str(item.valor).split())
    if not valor:
        return None, f'{NOMBRES_CAMPOS[item.campo]}: la propuesta estaba vacía.'
    if len(valor) > MAX_VALOR:
        return None, f'{NOMBRES_CAMPOS[item.campo]}: la propuesta es demasiado larga; revísala manualmente.'
    valor = _quitar_presuntivo_injustificado(item.campo, valor, item.evidencia)
    valor = formato_lista(valor) if item.campo in CAMPOS_LISTA else valor
    alertas = list(item.alertas) + _alertas_texto(item.campo, valor, item.evidencia)
    return item.model_copy(update={'valor': valor, 'alertas': alertas}), None


def _presiones_coherentes(campos: list[Sugerencia]) -> list[Sugerencia]:
    por_campo = {item.campo: item for item in campos}
    sistolica, diastolica = por_campo.get('presion_sistolica'), por_campo.get('presion_diastolica')
    if not sistolica or not diastolica or sistolica.valor > diastolica.valor:
        return campos
    aviso = 'La sistólica debe ser mayor que la diastólica.'
    return [item.model_copy(update={'ambiguo': True, 'alertas': [*item.alertas, aviso]})
            if item.campo in ('presion_sistolica', 'presion_diastolica') else item for item in campos]


def _revisar(item: Sugerencia) -> tuple[Sugerencia | None, str | None]:
    """Aplica las comprobaciones del tipo de campo a una propuesta con cita ya ubicada."""
    revisado, aviso = (_revisar_numerico if item.campo in NUMERICOS else _revisar_texto)(item)
    # Sobre la cita original: normalizar() quitaría los signos de pregunta.
    if revisado is not None and INCOMPRENSIBLE.search(revisado.evidencia.lower()):
        revisado = revisado.model_copy(update={'ambiguo': True})
    return revisado, aviso


def _aviso_sin_respaldo(campos: list[str]) -> str:
    if len(campos) > 4:
        return f'Se descartaron {len(campos)} propuestas que no estaban respaldadas por lo dictado.'
    return 'Se descartaron propuestas no respaldadas por lo dictado: ' + ', '.join(campos) + '.'


def validar_propuesta(salida: SalidaModelo, transcripcion: str) -> PropuestaClinica:
    """Verifica cada propuesta contra el dictado; descarta lo no respaldado y marca lo dudoso."""
    if OTRO_PACIENTE.search(normalizar(transcripcion)):
        return PropuestaClinica(bloqueada=True, advertencias=[
            'El dictado menciona a más de un paciente. Revisa la transcripción; no se aplicaron datos.'
        ])
    resultado = PropuestaClinica()
    if salida.multiples_pacientes or salida.identidad_incierta:
        resultado.advertencias.append('El modelo indicó que el dictado podría no ser de un solo paciente; verifícalo.')

    dictados = {item.campo: item for item in signos_vitales_dictados(transcripcion)}
    del_modelo = [_contrastar_con_dictado(item, dictados) for item in salida.campos]
    propuestos = {item.campo for item in salida.campos}
    respaldo = [item for campo, item in dictados.items() if campo not in propuestos]
    contenidos: dict[str, str] = {}
    sin_respaldo: list[str] = []
    for item in [*del_modelo, *respaldo]:
        if item.campo in contenidos:
            continue  # Se conserva la primera propuesta de cada campo.
        cita = ubicar_cita(item.evidencia, transcripcion)
        if cita is None:
            sin_respaldo.append(NOMBRES_CAMPOS[item.campo])
            continue
        revisado, aviso = _revisar(item.model_copy(update={'evidencia': cita}))
        if aviso:
            resultado.advertencias.append(aviso)
        if revisado is None:
            continue
        if revisado.campo not in NUMERICOS:
            repetido = next((campo for campo, valor in contenidos.items() if valor == normalizar(revisado.valor)), None)
            if repetido:
                aviso_repetido = f'Repite el contenido de {NOMBRES_CAMPOS[repetido]}.'
                revisado = revisado.model_copy(update={'alertas': [*revisado.alertas, aviso_repetido]})
        contenidos[revisado.campo] = normalizar(revisado.valor)
        resultado.campos.append(revisado)

    resultado.campos = _presiones_coherentes(resultado.campos)
    if sin_respaldo:
        resultado.advertencias.append(_aviso_sin_respaldo(list(dict.fromkeys(sin_respaldo))))
    if any(item.ambiguo for item in resultado.campos):
        resultado.advertencias.append('Hay datos ambiguos: complétalos manualmente.')
    resultado.advertencias = list(dict.fromkeys(resultado.advertencias))
    return resultado
