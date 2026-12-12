"""Compatibilidad p?blica del dominio de extracci?n cl?nica.

La implementaci?n se divide por responsabilidades; los imports hist?ricos
siguen funcionando desde ``app.consultas.domain.extraccion``.
"""
from .modelos import CampoClinico, PropuestaClinica, SalidaModelo, Sugerencia
from .reglas import (
    APROXIMADO,
    CAMPOS_CON_NEGACION,
    CAMPOS_LISTA,
    CIFRA,
    CONTEXTO_NO_ACTUAL,
    CORRECCION,
    DIAGNOSTICOS,
    DUDA,
    DUDA_EN_VALOR,
    EQUIVALENCIAS_DICTADAS,
    ETIQUETAS_VITALES,
    INCOMPRENSIBLE,
    MAX_PALABRAS_CITA,
    MAX_VALOR,
    MIN_PALABRAS_NUEVAS,
    NEGACION,
    NEGACION_EN_VALOR,
    NOMBRES_CAMPOS,
    NUMEROS_EN_PALABRAS,
    NUMERICOS,
    OTRO_PACIENTE,
    PALABRAS_DE_REDACCION,
    PATRON_PRESION,
    PATRON_TALLA_EN_METROS,
    PATRON_TEMPERATURA_INVERTIDA,
    RANGOS,
    SIMILITUD_MINIMA_CITA,
    TERMINOS_SENSIBLES,
    TODAS_LAS_ETIQUETAS,
    UNIDADES_EN_PALABRAS,
)
from .texto import (
    _a_una_letra, _alertas_texto, _palabras, _palabras_de_contenido,
    _palabras_no_dictadas, _posibles_erratas, _quitar_presuntivo_injustificado,
    _ubicar_fragmento, formato_lista, normalizar, numeros_en, ubicar_cita,
)
from .signos_vitales import (
    _contrastar_con_dictado, _frase_de, _numero_respaldado, _palabras_a_numero,
    _revisar_numerico, signos_vitales_dictados,
)
from .validacion import (
    _aviso_sin_respaldo, _presiones_coherentes, _revisar, _revisar_texto,
    validar_propuesta,
)
