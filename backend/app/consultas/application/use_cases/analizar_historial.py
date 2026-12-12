from collections.abc import Callable, Sequence

from app.consultas.application.ports.analizador_historial import AnalizadorHistorial, MensajeConversacion
from app.consultas.application.ports.historial_clinico_repository import HistorialClinicoRepository
from app.consultas.application.services.contexto_historial import (
    construir_contexto_seleccionado, preparar_candidatos,
)


class AnalizarHistorial:
    def __init__(self, repositorio: HistorialClinicoRepository,
                 obtener_analizador: Callable[[], AnalizadorHistorial]):
        self.repositorio = repositorio
        self.obtener_analizador = obtener_analizador

    async def ejecutar(
        self, paciente_id: int, pregunta: str, conversacion: Sequence[MensajeConversacion]
    ) -> dict[str, object]:
        if await self.repositorio.obtener_paciente(paciente_id) is None:
            raise LookupError('Paciente no encontrado.')

        documentos = await self.repositorio.listar_documentos_historial(paciente_id)
        analizador = self.obtener_analizador()
        candidatos = preparar_candidatos(documentos, pregunta)
        seleccion_ia = await analizador.seleccionar_fuentes_historial(
            candidatos.texto, pregunta, conversacion
        )
        contexto = construir_contexto_seleccionado(
            candidatos.documentos, seleccion_ia.claves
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
