from typing import Protocol

from app.consultas.domain.entities import MedicoVigente


class ConsultaRepository(Protocol):
    async def buscar_pacientes(
        self, buscar: str, pagina: int, limite: int
    ) -> dict[str, object]: ...

    async def obtener_paciente(self, paciente_id: int) -> dict[str, object] | None: ...

    async def listar_historial(
        self, paciente_id: int, pagina: int, limite: int
    ) -> dict[str, object]: ...

    async def medico_vigente(self, usuario_id: int) -> MedicoVigente | None: ...
    async def crear(self, datos, usuario_id: int, medico: MedicoVigente) -> tuple[dict, bool]: ...
