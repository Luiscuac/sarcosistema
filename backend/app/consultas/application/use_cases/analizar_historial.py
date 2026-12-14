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
        intencion = await analizador.interpretar_pregunta_historial(pregunta, conversacion)
        candidatos = preparar_candidatos(
            documentos, pregunta, areas_prioritarias=intencion.areas,
            terminos_busqueda=intencion.terminos_busqueda,
        )
        seleccion_ia = await analizador.seleccionar_fuentes_historial(
            candidatos.texto, pregunta, conversacion,
            pistas_busqueda=(
                f"Áreas: {', '.join(intencion.areas)}. "
                f"Términos: {', '.join(intencion.terminos_busqueda)}."
            ),
        )
        contexto = construir_contexto_seleccionado(
            candidatos.documentos, seleccion_ia.claves
        )
        buscar_guias = getattr(self.repositorio, 'buscar_guias_clinicas', None)
        fragmentos_guias = (
            await buscar_guias(pregunta, intencion.terminos_busqueda, contexto.texto)
            if buscar_guias else []
        )
        contexto_respuesta = contexto.texto
        if fragmentos_guias:
            secciones_guias = '\n\n'.join(
                f"Guía: {guia['titulo']} | Versión: {guia['version']} | "
                f"Página: {guia['pagina']} | Fuente: {guia['fuente_url']}\n{guia['texto']}"
                for guia in fragmentos_guias
            )
            contexto_respuesta += (
                '\n\nREFERENCIAS GENERALES DE GUÍAS (no son datos del paciente):\n'
                + secciones_guias
            )
        resultado = await analizador.analizar_historial(
            contexto_respuesta, pregunta, conversacion
        )
        return {
            'respuesta': resultado.respuesta,
            'modelo': analizador.modelo,
            'fuentes': contexto.fuentes,
            'fuentes_guias': [{
                'id': guia['documento_id'], 'fragmento_id': guia['fragmento_id'],
                'titulo': guia['titulo'], 'fuente_url': guia['fuente_url'],
                'licencia': guia['licencia'], 'version': guia['version'],
                'pagina': guia['pagina'], 'sha256': guia['sha256'],
            } for guia in fragmentos_guias],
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
