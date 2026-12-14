from typing import Protocol


class HistorialClinicoRepository(Protocol):
    async def obtener_paciente(self, paciente_id: int) -> dict | None: ...
    async def listar_documentos_historial(self, paciente_id: int) -> list[dict]: ...

    async def buscar_guias_clinicas(
        self, pregunta: str, terminos: list[str], contexto: str = ''
    ) -> list[dict]: ...
