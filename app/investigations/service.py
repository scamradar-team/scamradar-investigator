"""Casos de uso de la entrada REST: aceptar y reintentar investigaciones."""

from app.investigations.gateway import InvestigationGateway
from app.investigations.models import Investigation, RetryInvestigationRequest, StartInvestigationRequest
from app.investigations.runner import InvestigationRunner


class InvestigationService:
    """Crea o reintenta el trabajo mediante analysis y lo encola; no espera su resultado.

    La autorización del caso, la idempotencia por clave y la regla de un trabajo activo por caso
    las aplica analysis al persistir (ver docs/persistencia-investigaciones.md).
    """

    def __init__(self, gateway: InvestigationGateway, runner: InvestigationRunner) -> None:
        self._gateway = gateway
        self._runner = runner

    async def start(self, request: StartInvestigationRequest) -> Investigation:
        """Acepta una investigación. Un reenvío con la misma clave devuelve el mismo trabajo sin duplicarlo.

        Raises:
            InvestigationNotFoundError, InvestigationConflictError, PersistenceUnavailableError.
        """
        subject_id = request.identity.subject_id
        investigation, created = await self._gateway.create(request.case_id, subject_id, request.idempotency_key)
        if created:
            self._runner.schedule(investigation, subject_id)
        return investigation

    async def retry(self, investigation_id: str, request: RetryInvestigationRequest) -> Investigation:
        """Reintenta explícitamente una investigación FAILED (mismo trabajo, `attempt` + 1)."""
        subject_id = request.identity.subject_id
        investigation, accepted = await self._gateway.retry(investigation_id, subject_id, request.idempotency_key)
        if accepted:
            self._runner.schedule(investigation, subject_id)
        return investigation
