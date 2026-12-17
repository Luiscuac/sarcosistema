from dataclasses import dataclass
import re
import unicodedata


LIMITE_CARACTERES_CANDIDATOS = 12000
LIMITE_CARACTERES_CONTEXTO = 12000


@dataclass(frozen=True)
class CandidatosHistorial:
    texto: str
    documentos: list[dict]
    recortado: bool


@dataclass(frozen=True)
class ContextoSeleccionado:
    texto: str
    fuentes: list[dict]
    recortado: bool


def preparar_candidatos(documentos, pregunta: str = '',
                        limite_caracteres: int = LIMITE_CARACTERES_CANDIDATOS,
                        areas_prioritarias: list[str] | None = None,
                        terminos_busqueda: list[str] | None = None):
    """Limita el contexto, dando espacio primero a las áreas clínicas relevantes."""
    documentos = sorted(
        documentos,
        key=lambda documento: 0 if documento.get('tipo') == 'dato_relevante' else 1,
    )
    tipos_prioritarios = (
        areas_prioritarias
        if areas_prioritarias is not None
        else tipos_prioritarios_pregunta(pregunta)
    )
    prioridades = {tipo: indice for indice, tipo in enumerate(tipos_prioritarios)}
    terminos = [_normalizar_busqueda(termino) for termino in (terminos_busqueda or [])]
    terminos = [termino for termino in terminos if termino]
    if prioridades or terminos:
        documentos = sorted(documentos, key=lambda d: str(d.get('fecha') or ''), reverse=True)
        documentos.sort(key=lambda d: sum(
            termino in _normalizar_busqueda(' '.join((str(d.get('titulo') or ''), str(d.get('referencia') or ''), str(d.get('contenido') or ''))))
            for termino in terminos
        ), reverse=True)
        if prioridades:
            documentos.sort(key=lambda d: min(
                (prioridades.get(tipo, len(prioridades)) for tipo in tipos_de_documento(d)),
                default=len(prioridades),
            ))

    bloques = []
    caracteres = 0
    for documento in documentos:
        clave = f"{documento['tipo']}:{documento['id']}"
        bloque = _formatear_documento(documento, clave)
        separador = 2 if bloques else 0
        if caracteres + separador + len(bloque) > limite_caracteres:
            continue
        bloques.append((documento, clave, bloque))
        caracteres += separador + len(bloque)

    return CandidatosHistorial(
        texto='\n\n'.join(bloque for _, _, bloque in bloques),
        documentos=[documento for documento, _, _ in bloques],
        recortado=len(bloques) < len(documentos),
    )


def _normalizar_busqueda(texto: str) -> str:
    normalizado = unicodedata.normalize('NFKD', texto.casefold())
    normalizado = ''.join(c for c in normalizado if not unicodedata.combining(c))
    return re.sub(r'[^a-z0-9]+', ' ', normalizado).strip()


def tipos_prioritarios_pregunta(pregunta: str) -> list[str]:
    texto = unicodedata.normalize('NFKD', pregunta.casefold())
    texto = ''.join(c for c in texto if not unicodedata.combining(c))
    texto = re.sub(r'[^a-z0-9]+', ' ', texto)
    terminos = {
        'dato_relevante': (
            'dato relevante', 'datos relevantes', 'antecedente', 'alergia',
            'cirugia', 'medicamento permanente', 'enfermedad cronica',
        ),
        'consulta': (
            'talla', 'estatura', 'peso', 'temperatura', 'presion', 'pulso',
            'frecuencia cardiaca', 'frecuencia respiratoria', 'saturacion',
            'signos vitales', 'consulta', 'consultas', 'historial clinico', 'evolucion clinica',
        ),
        'ecografia': ('ecografia', 'ultrason'),
        'laboratorio': ('laboratorio', 'hemograma', 'glucosa', 'creatinina', 'analitica', 'analisis de sangre'),
        'rayos_x': ('rayos x', 'radiografia', 'radiologia', 'placa'),
        'recetas': ('receta', 'medicamento', 'farmacia'),
    }
    return [tipo for tipo, expresiones in terminos.items()
            if any(expresion in texto for expresion in expresiones)]


def terminos_busqueda_pregunta(pregunta: str) -> list[str]:
    texto = unicodedata.normalize('NFKD', pregunta.casefold())
    texto = ''.join(c for c in texto if not unicodedata.combining(c))
    texto = re.sub(r'[^a-z0-9]+', ' ', texto)
    candidatos = {
        'dato_relevante': ('dato relevante', 'antecedente', 'alergia', 'cirugia', 'medicamento permanente'),
        'talla': ('talla', 'estatura', 'altura'),
        'peso': ('peso',),
        'temperatura': ('temperatura',),
        'presion': ('presion', 'arterial'),
        'frecuencia cardiaca': ('frecuencia cardiaca', 'pulso'),
        'frecuencia respiratoria': ('frecuencia respiratoria', 'respiracion'),
        'saturacion': ('saturacion', 'oxigeno'),
        'ecografia': ('ecografia', 'ultrason'),
        'laboratorio': ('laboratorio', 'hemograma', 'glucosa', 'creatinina'),
        'radiologia': ('rayos x', 'radiografia', 'radiologia', 'placa'),
        'receta': ('receta', 'medicamento', 'farmacia'),
    }
    encontrados = []
    for expresiones in candidatos.values():
        encontrados.extend(expresion for expresion in expresiones if expresion in texto)
    return list(dict.fromkeys(encontrados))


def tipos_de_documento(documento: dict) -> set[str]:
    tipo = documento.get('tipo')
    return {
        'ecografia': {'ecografia'},
        'laboratorio': {'laboratorio'},
        'rayos_x': {'rayos_x', 'rayos_x_externo'},
        'recetas': {'receta_enfermeria', 'receta_farmacia'},
        'consulta': {'consulta'},
        'dato_relevante': {'dato_relevante'},
    }.get(tipo, set())


def construir_contexto_seleccionado(documentos, claves_seleccionadas,
                                    limite_caracteres: int = LIMITE_CARACTERES_CONTEXTO):
    """Valida claves contra candidatos y arma el contexto que recibirá el modelo redactor."""
    por_clave = {f"{doc['tipo']}:{doc['id']}": doc for doc in documentos}
    seleccionados = []
    caracteres = 0
    for clave in dict.fromkeys(claves_seleccionadas):
        documento = por_clave.get(clave)
        if documento is None:
            continue
        bloque = _formatear_documento(documento, clave)
        separador = 2 if seleccionados else 0
        if caracteres + separador + len(bloque) > limite_caracteres:
            continue
        seleccionados.append((documento, clave, bloque))
        caracteres += separador + len(bloque)

    seleccionados.sort(key=lambda item: (
        str(item[0].get('fecha') or ''), item[0]['tipo'], item[0]['id']
    ))
    fuentes = [{
        'id': doc['id'], 'clave': clave, 'tipo': doc['tipo'], 'titulo': doc['titulo'],
        'referencia': doc.get('referencia'), 'fecha': doc.get('fecha'),
        'motivo': doc.get('motivo'), 'solicitud_id': doc.get('solicitud_id'),
        'estudio_id': doc.get('estudio_id'), 'extracto': _extraer_extracto(doc.get('contenido')),
    } for doc, clave, _ in seleccionados]
    return ContextoSeleccionado(
        texto='\n\n'.join(bloque for _, _, bloque in seleccionados),
        fuentes=fuentes,
        recortado=len(seleccionados) < len(claves_seleccionadas),
    )


def _formatear_documento(documento: dict, clave: str) -> str:
    referencia = documento.get('referencia') or f"#{documento['id']}"
    return (
        f"Fuente clínica [{clave}] | {documento['tipo']} | {documento['titulo']} | "
        f"Referencia: {referencia} | Fecha: {documento.get('fecha') or 'sin fecha'}\n"
        f"{documento.get('contenido') or ''}"
    )


def _extraer_extracto(contenido, limite: int = 600) -> str:
    texto = re.sub(r'\s+', ' ', str(contenido or '')).strip()
    if len(texto) <= limite:
        return texto
    return f"{texto[:limite].rstrip()}…"
