"""Entrada REST de investigaciones, consumida solo por el BFF (scamradar-bff/docs/integration.md)."""

import hmac
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Path, Request

from app.investigations.models import Investigation, RetryInvestigationRequest, StartInvestigationRequest
from app.investigations.service import InvestigationService
from app.rest.errors import UnauthenticatedError


def require_bff(request: Request, authorization: Annotated[str | None, Header()] = None) -> None:
    """Exige `Authorization: Bearer <BFF_INTERNAL_TOKEN>`; compara en tiempo constante."""
    expected = f"Bearer {request.app.state.settings.bff_internal_token.get_secret_value()}"
    if not hmac.compare_digest((authorization or "").encode(), expected.encode()):
        raise UnauthenticatedError


def get_service(request: Request) -> InvestigationService:
    return request.app.state.investigations


router = APIRouter(prefix="/v1/investigations", tags=["investigaciones"], dependencies=[Depends(require_bff)])
Service = Annotated[InvestigationService, Depends(get_service)]
InvestigationId = Annotated[str, Path(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_-]+$")]


@router.post("", status_code=202, response_model=Investigation, response_model_by_alias=True)
async def start_investigation(body: StartInvestigationRequest, service: Service) -> Investigation:
    """Acepta una investigación y responde 202 sin esperar al agente.

    El trabajo queda persistido en analysis; su estado se consulta a través del BFF y analysis.
    Repetir la solicitud con la misma `idempotencyKey` y caso devuelve el mismo trabajo.
    """
    return await service.start(body)


@router.post("/{investigation_id}/retry", status_code=202, response_model=Investigation, response_model_by_alias=True)
async def retry_investigation(investigation_id: InvestigationId, body: RetryInvestigationRequest, service: Service) -> Investigation:
    """Reintenta explícitamente una investigación fallida; no duplica informes."""
    return await service.retry(investigation_id, body)
