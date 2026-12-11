from collections.abc import Callable, Sequence

from app.consultas.application.ports.analizador_historial import AnalizadorHistorial, MensajeConversacion
from app.consultas.application.ports.historial_clinico_repository import HistorialClinicoRepository
from app.consultas.application.services.contexto_historial import (
    construir_contexto_seleccionado, preparar_candidatos,
    tipos_de_documento, tipos_prioritarios_pregunta,
)


class AnalizarHistorial:
    def __init__(self, repositorio: HistorialClinicoRepository,
                 obtener_analizador: Callable[[], AnalizadorHistorial]):
        self.repositorio = repositorio
        self.obtener_analizador = obtener_analizador

    async def ejecutar(
        self, paciente_id: int, pregunta: str, conversacion: Sequence[MensajeConversacion]
    ):
        if await self.repositorio.obtener_paciente(paciente_id) is None:
            raise LookupError('Paciente no encontrado.')

        documentos = await self.repositorio.listar_documentos_historial(paciente_id)
        analizador = self.obtener_analizador()
        candidatos = preparar_candidatos(documentos, pregunta)
        seleccion_ia = await analizador.seleccionar_fuentes_historial(
            candidatos.texto, pregunta, conversacion
        )
        claves_seleccionadas = list(seleccion_ia.claves)
        tipos_preguntados = set(tipos_prioritarios_pregunta(pregunta))
        if tipos_preguntados:
            claves_seleccionadas.extend(
                f"{doc['tipo']}:{doc['id']}" for doc in candidatos.documentos
                if tipos_de_documento(doc) & tipos_preguntados
            )
        contexto = construir_contexto_seleccionado(candidatos.documentos, claves_seleccionadas)
        # El selector puede devolver claves vacías o inválidas aunque el paciente
        # sí tenga documentos. En ese caso usamos los candidatos acotados para no
        # responder que falta acceso a evidencia que sí recuperó el repositorio.
        if candidatos.documentos and not contexto.fuentes:
            claves_candidatas = [f"{doc['tipo']}:{doc['id']}" for doc in candidatos.documentos]
            contexto = construir_contexto_seleccionado(
                candidatos.documentos, claves_candidatas
            )
        resultado = await analizador.analizar_historial(
            contexto.texto, pregunta, conversacion
        )
        return {
            'respuesta': resultado.respuesta,
            'modelo': analizador.modelo,
            'fuentes': contexto.fuentes,
            'fuentes_analizadas': len(contexto.fuentes),
            'fuentes_disponibles': len(documentos),
            'fuentes_relevantes': len(candidatos.documentos),
            # Alias conservados para clientes anteriores.
            'consultas_analizadas': len(contexto.fuentes),
            'consultas_disponibles': len(documentos),
            'consultas_relevantes': len(candidatos.documentos),
            'contexto_recortado': candidatos.recortado or contexto.recortado,
            'requiere_revision': True,
        }
