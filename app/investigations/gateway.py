"""Puerto de persistencia de investigaciones en scamradar-analysis.

El investigador no tiene base propia: trabajos, estados e informes viven en analysis. Mientras
analysis no exponga ese contrato gRPC (ver docs/persistencia-investigaciones.md) se usa
UnconfiguredInvestigationGateway, que falla de forma explícita en lugar de guardar en memoria.
"""

from typing import Protocol

from app.investigations.models import FailureCode, Investigation, InvestigationReport


class InvestigationNotFoundError(Exception):
    """El caso o la investigación no existe o pertenece a otro usuario (no se distingue)."""


class InvestigationConflictError(Exception):
    """Clave de idempotencia reutilizada con otros datos, trabajo activo para el caso o estado inválido."""


class PersistenceUnavailableError(Exception):
    """analysis no responde o la integración de persistencia aún no existe."""


class InvestigationGateway(Protocol):
    """Operaciones de persistencia. Todas validan la propiedad con `subject_id` en analysis."""

    async def create(self, case_id: str, subject_id: str, idempotency_key: str) -> tuple[Investigation, bool]:
        """Crea el trabajo en PENDING, o devuelve el existente para la misma clave y caso.

        Returns:
            (investigación, creada): `creada` es False cuando la clave ya se había aceptado.
        Raises:
            InvestigationNotFoundError: el caso no existe o es de otro usuario.
            InvestigationConflictError: clave usada con otro caso, o ya hay un trabajo activo del caso.
        """
        ...

    async def retry(self, investigation_id: str, subject_id: str, idempotency_key: str) -> tuple[Investigation, bool]:
        """Vuelve un trabajo FAILED a PENDING e incrementa `attempt`; idempotente por clave.

        Raises:
            InvestigationNotFoundError, InvestigationConflictError (si no está en FAILED).
        """
        ...

    async def mark_running(self, investigation_id: str) -> None:
        """PENDING → RUNNING."""
        ...

    async def complete(self, investigation_id: str, subject_id: str, report: InvestigationReport) -> None:
        """RUNNING → COMPLETED guardando el informe. Repetirlo no duplica informes."""
        ...

    async def fail(self, investigation_id: str, code: FailureCode) -> None:
        """RUNNING o PENDING → FAILED con `failure_code`."""
        ...


class UnconfiguredInvestigationGateway:
    """Implementación por defecto hasta que analysis exponga la persistencia de investigaciones."""

    _MESSAGE = "La persistencia de investigaciones en scamradar-analysis aún no está disponible."

    async def create(self, case_id: str, subject_id: str, idempotency_key: str) -> tuple[Investigation, bool]:
        raise PersistenceUnavailableError(self._MESSAGE)

    async def retry(self, investigation_id: str, subject_id: str, idempotency_key: str) -> tuple[Investigation, bool]:
        raise PersistenceUnavailableError(self._MESSAGE)

    async def mark_running(self, investigation_id: str) -> None:
        raise PersistenceUnavailableError(self._MESSAGE)

    async def complete(self, investigation_id: str, subject_id: str, report: InvestigationReport) -> None:
        raise PersistenceUnavailableError(self._MESSAGE)

    async def fail(self, investigation_id: str, code: FailureCode) -> None:
        raise PersistenceUnavailableError(self._MESSAGE)
