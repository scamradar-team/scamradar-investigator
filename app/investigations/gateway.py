"""Puerto de persistencia de investigaciones en scamradar-analysis.

El investigador no tiene base propia: trabajos, estados e informes viven en analysis. La
implementación real es `AnalysisInvestigationGateway` (`app/grpc_clients/`); si no se configuró
ANALYSIS_GRPC_TARGET se usa `UnconfiguredInvestigationGateway`, que falla de forma explícita.
"""

from typing import Protocol

from app.identity import IdentityContext
from app.investigations.models import FailureCode, Investigation, InvestigationReport


class InvestigationNotFoundError(Exception):
    """El caso o la investigación no existe o pertenece a otro usuario (no se distingue)."""


class InvestigationConflictError(Exception):
    """Clave de idempotencia reutilizada con otros datos, o transición de estado no permitida."""


class PersistenceUnavailableError(Exception):
    """analysis no responde, no está configurado o no soporta la operación."""


class InvestigationGateway(Protocol):
    """Operaciones de persistencia. analysis valida la propiedad con `identity.subject_id`."""

    async def create(self, case_id: str, identity: IdentityContext, idempotency_key: str) -> tuple[Investigation, bool]:
        """Crea el trabajo en PENDING, o devuelve el existente para la misma clave y caso.

        Returns:
            (investigación, ejecutar): `ejecutar` es True si el trabajo está PENDING y debe encolarse.
            Encolar dos veces es seguro: `mark_running` solo deja pasar a uno.
        Raises:
            InvestigationNotFoundError: el caso no existe o es de otro usuario.
            InvestigationConflictError: la clave ya se usó con otro caso.
        """
        ...

    async def retry(self, investigation_id: str, identity: IdentityContext, idempotency_key: str) -> tuple[Investigation, bool]:
        """Vuelve un trabajo FAILED a PENDING e incrementa `attempt`; idempotente por clave.

        Raises:
            InvestigationNotFoundError, InvestigationConflictError (si no está en FAILED),
            PersistenceUnavailableError (si analysis no soporta reintentos).
        """
        ...

    async def mark_running(self, investigation_id: str, identity: IdentityContext) -> None:
        """PENDING → RUNNING. Lanza InvestigationConflictError si otro proceso ya lo tomó."""
        ...

    async def complete(self, investigation_id: str, identity: IdentityContext, report: InvestigationReport) -> None:
        """RUNNING → COMPLETED guardando el informe. Repetirlo no duplica informes."""
        ...

    async def fail(self, investigation_id: str, identity: IdentityContext, code: FailureCode) -> None:
        """RUNNING o PENDING → FAILED con `code`."""
        ...


class UnconfiguredInvestigationGateway:
    """Se usa cuando no se configuró ANALYSIS_GRPC_TARGET. No guarda nada en memoria."""

    _MESSAGE = "La persistencia de investigaciones en scamradar-analysis no está configurada (ANALYSIS_GRPC_TARGET)."

    async def create(self, case_id: str, identity: IdentityContext, idempotency_key: str) -> tuple[Investigation, bool]:
        raise PersistenceUnavailableError(self._MESSAGE)

    async def retry(self, investigation_id: str, identity: IdentityContext, idempotency_key: str) -> tuple[Investigation, bool]:
        raise PersistenceUnavailableError(self._MESSAGE)

    async def mark_running(self, investigation_id: str, identity: IdentityContext) -> None:
        raise PersistenceUnavailableError(self._MESSAGE)

    async def complete(self, investigation_id: str, identity: IdentityContext, report: InvestigationReport) -> None:
        raise PersistenceUnavailableError(self._MESSAGE)

    async def fail(self, investigation_id: str, identity: IdentityContext, code: FailureCode) -> None:
        raise PersistenceUnavailableError(self._MESSAGE)
