"""Constantes, etiquetas y patrones usados al validar propuestas cl?nicas."""
import re

NOMBRES_CAMPOS = {
    'motivo_consulta': 'Motivo de consulta', 'sintomas': 'Síntomas', 'enfermedad_actual': 'Enfermedad actual',
    'antecedentes': 'Antecedentes', 'examen_fisico': 'Examen físico', 'hallazgos': 'Hallazgos',
    'observaciones': 'Observaciones', 'evaluacion_clinica': 'Evaluación clínica',
    'diagnostico_principal': 'Diagnóstico principal', 'diagnosticos_secundarios': 'Diagnósticos secundarios',
    'tratamiento': 'Tratamiento', 'medicamentos': 'Medicamentos', 'indicaciones': 'Indicaciones',
    'estudios_solicitados': 'Estudios solicitados', 'referencias': 'Referencias',
    'recomendaciones': 'Recomendaciones', 'plan_seguimiento': 'Seguimiento', 'peso_kg': 'Peso',
    'talla_cm': 'Talla', 'temperatura_c': 'Temperatura', 'frecuencia_cardiaca': 'Frecuencia cardíaca',
    'frecuencia_respiratoria': 'Frecuencia respiratoria', 'presion_sistolica': 'Presión sistólica',
    'presion_diastolica': 'Presión diastólica', 'saturacion_oxigeno': 'Saturación de oxígeno',
    'dolor_escala': 'Escala de dolor',
}

RANGOS = {
    'peso_kg': (0.3, 400), 'talla_cm': (25, 250), 'temperatura_c': (30, 45),
    'frecuencia_cardiaca': (20, 260), 'frecuencia_respiratoria': (4, 90),
    'presion_sistolica': (50, 300), 'presion_diastolica': (20, 200), 'saturacion_oxigeno': (40, 100),
    'dolor_escala': (0, 10),
}

NUMERICOS = frozenset(RANGOS)

DIAGNOSTICOS = frozenset({'diagnostico_principal', 'diagnosticos_secundarios', 'evaluacion_clinica'})

CAMPOS_CON_NEGACION = frozenset({'sintomas', 'antecedentes', 'examen_fisico', 'hallazgos', *DIAGNOSTICOS})

CAMPOS_LISTA = frozenset({
    'sintomas', 'antecedentes', 'examen_fisico', 'hallazgos', 'diagnosticos_secundarios',
    'medicamentos', 'indicaciones', 'estudios_solicitados', 'recomendaciones',
})

PALABRAS_DE_REDACCION = frozenset({
    'niega', 'refiere', 'paciente', 'evolucion', 'presuntivo', 'presuntiva', 'control', 'dias', 'semana',
    'semanas', 'horas', 'meses', 'cada', 'durante', 'desde', 'hace', 'tratamiento', 'leve', 'aguda', 'agudo',
})

MIN_PALABRAS_NUEVAS = 3

MAX_VALOR = 2000

MAX_PALABRAS_CITA = 150

SIMILITUD_MINIMA_CITA = 0.75

NUMEROS_EN_PALABRAS = {
    'cero': 0, 'un': 1, 'uno': 1, 'una': 1, 'dos': 2, 'tres': 3, 'cuatro': 4, 'cinco': 5, 'seis': 6,
    'siete': 7, 'ocho': 8, 'nueve': 9, 'diez': 10, 'once': 11, 'doce': 12, 'trece': 13, 'catorce': 14,
    'quince': 15, 'dieciseis': 16, 'diecisiete': 17, 'dieciocho': 18, 'diecinueve': 19, 'veinte': 20,
    'veintiun': 21, 'veintiuno': 21, 'veintidos': 22, 'veinticuatro': 24, 'veinticinco': 25, 'treinta': 30,
    'cuarenta': 40, 'cincuenta': 50, 'sesenta': 60, 'setenta': 70, 'ochenta': 80, 'noventa': 90,
    'cien': 100, 'ciento': 100, 'doscientos': 200, 'trescientos': 300, 'cuatrocientos': 400,
    'quinientos': 500, 'seiscientos': 600, 'ochocientos': 800, 'mil': 1000,
    'media': 0.5, 'medio': 0.5, 'semana': 7, 'semanas': 7, 'mes': 30, 'meses': 30, 'quincena': 15,
}

TERMINOS_SENSIBLES = {
    'vo': r'\bv\.?o\b', 'iv': r'\bi\.?v\b', 'im': r'\bi\.?m\b', 'sc': r'\bs\.?c\b', 'sl': r'\bs\.?l\b',
    'mg': r'\bmg\b', 'mcg': r'\bmcg\b', 'ml': r'\bml\b', 'g': r'\b\d+\s*g\b', 'ui': r'\bui\b',
    'via oral': r'\bvia oral\b|\boral\b', 'intravenosa': r'\bintravenos', 'intramuscular': r'\bintramuscular',
    'subcutanea': r'\bsubcutane', 'comprimido': r'\bcomprimid', 'tableta': r'\btableta', 'capsula': r'\bcapsula',
    'jarabe': r'\bjarabe', 'ampolla': r'\bampolla', 'gotas': r'\bgotas\b',
}

EQUIVALENCIAS_DICTADAS = {
    'mg': r'\bmg\b|miligramo', 'mcg': r'\bmcg\b|microgramo', 'ml': r'\bml\b|mililitro|cc\b', 'g': r'\bg\b|gramo',
    'vo': r'\bvo\b|oral|tomad|tome|boca', 'via oral': r'oral|tomad|tome|boca', 'ui': r'\bui\b|unidades',
}

NEGACION = re.compile(r'\b(?:no|niega|niegan|negad[oa]s?|sin|nunca|tampoco|ni|ninguna?|descarta)\b')

NEGACION_EN_VALOR = re.compile(r'\b(?:no|niega|negad[oa]s?|negativ[oa]s?|sin|ausencia|ninguna?|descarta|ni)\b')

DUDA = re.compile(r'\b(?:creo|parece|posible|posiblemente|probable|probablemente|sospech\w*|quizas?|presunt\w*|impresion|podria|tal vez)\b')

DUDA_EN_VALOR = re.compile(r'\b(?:presunt\w*|posible|probable|sospech\w*|a descartar|d/c|impresion)\b')

CORRECCION = re.compile(r'\b(?:perd[oó]n|corrijo|mejor dicho)\b', re.I)

APROXIMADO = re.compile(r'\b(?:creo|cerca de|aproximadamente|mas o menos|alrededor de|unos|unas)\b')

INCOMPRENSIBLE = re.compile(r'\?|\b(?:no se entiende|inaudible|no estoy seguro)\b')

OTRO_PACIENTE = re.compile(r'\b(?:otro|otra|segundo|segunda) paciente\b|\bvarios pacientes\b')

CIFRA = r'\d{1,3}(?:[.,]\d{1,2})?'

UNIDADES_EN_PALABRAS = r'uno|dos|tres|cuatro|cinco|seis|siete|ocho|nueve'

ETIQUETAS_VITALES = {
    'temperatura_c': r'temperatura',
    'frecuencia_cardiaca': r'frecuencia\s+card[ií]aca|pulso',
    'frecuencia_respiratoria': r'frecuencia\s+respiratoria',
    'saturacion_oxigeno': r'saturaci[oó]n(?:\s+de\s+ox[ií]geno)?',
    'presion_sistolica': r'(?:presi[oó]n\s+)?sist[oó]lica',
    'presion_diastolica': r'(?:presi[oó]n\s+)?diast[oó]lica',
    'peso_kg': r'peso|pesa',
    'talla_cm': r'talla|mide|estatura',
    'dolor_escala': r'dolor(?:\s+escala)?',
}

TODAS_LAS_ETIQUETAS = '|'.join(ETIQUETAS_VITALES.values()) + r'|presi[oó]n'

PATRON_PRESION = re.compile(
    rf'\bpresi[oó]n(?:\s+arterial)?\b[^.;\n\d]{{0,30}}?(?P<alta>{CIFRA})\s*(?:sobre|/|con)\s*(?P<baja>{CIFRA})', re.I)

PATRON_TEMPERATURA_INVERTIDA = re.compile(rf'(?P<valor>{CIFRA})\s*(?:grados\s+)?de\s+(?:temperatura|fiebre)\b', re.I)

PATRON_TALLA_EN_METROS = re.compile(
    rf'\b(?:un|1)\s+metro\s+(?:con\s+)?(?P<cm>\d{{1,2}}\b|[a-z]+(?:\s+y\s+(?:{UNIDADES_EN_PALABRAS}))?)', re.I)

CONTEXTO_NO_ACTUAL = re.compile(
    r'\b(?:baj[oó]|bajad[oa]|subi[oó]|subid[oa]|perdi[oó]|perdid[oa]|gan[oó]|ganad[oa]|aument[oó]|aumentad[oa]'
    r'|ayer|antes|anterior|habitual)\b', re.I)
