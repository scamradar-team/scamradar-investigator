"""Casos de uso de la entrada REST: aceptar y reintentar investigaciones."""

from app.investigations.gateway import InvestigationGateway
from app.investigations.models import Investigation, RetryInvestigationRequest, StartInvestigationRequest
from app.investigations.runner import InvestigationRunner


class InvestigationService:
    """Crea o reintenta el trabajo mediante analysis y lo encola; no espera su resultado.

    La idempotencia por clave la aplica analysis al persistir; la propiedad del caso se verifica
    antes de crear el trabajo (ver docs/persistencia-investigaciones.md).
    """

    def __init__(self, gateway: InvestigationGateway, runner: InvestigationRunner) -> None:
        self._gateway = gateway
        self._runner = runner

    async def start(self, request: StartInvestigationRequest) -> Investigation:
        """Acepta una investigación. Un reenvío con la misma clave devuelve el mismo trabajo sin duplicarlo.
        Si el trabajo sigue PENDING se vuelve a encolar; solo una ejecución logra tomarlo.

        Raises:
            InvestigationNotFoundError, InvestigationConflictError, PersistenceUnavailableError.
        """
        identity = request.identity
        investigation, pending = await self._gateway.create(request.case_id, identity, request.idempotency_key)
        if pending:
            self._runner.schedule(investigation, identity)
        return investigation

    async def retry(self, investigation_id: str, request: RetryInvestigationRequest) -> Investigation:
        """Reintenta explícitamente una investigación FAILED (mismo trabajo, `attempt` + 1)."""
        identity = request.identity
        investigation, pending = await self._gateway.retry(investigation_id, identity, request.idempotency_key)
        if pending:
            self._runner.schedule(investigation, identity)
        return investigation
