"""Cliente gRPC de casos y análisis en scamradar-analysis (servicio `scamradar.cases.v1.Cases`)."""

import grpc

from app.grpc_clients.connection import NOT_FOUND_CODES, GrpcConnection, describe, status_of
from app.grpc_clients.generated import cases_pb2, cases_pb2_grpc
from app.grpc_clients.mapping import UnexpectedResponseError, to_analysis, to_case
from app.identity import IdentityContext
from app.mcp_server.gateways import AnalysisView, CaseNotFoundError, CaseView, GatewayUnavailableError, RelatedCaseView
from app.mcp_server.related_cases import find_related

SERVICE = "scamradar-analysis"
# ListCases devuelve como máximo 100 casos por página; se revisan hasta 500 casos recientes.
PAGE_SIZE = 100
MAX_PAGES = 5


class AnalysisCasesClient:
    """Implementa `CaseGateway` y `AnalysisGateway`.

    Envía el token interno (`x-internal-token`) y la identidad del usuario (`x-scamradar-identity`);
    analysis filtra por propietario. Un caso inexistente o ajeno se informa igual (`CaseNotFoundError`).
    """

    def __init__(self, connection: GrpcConnection) -> None:
        self._connection = connection

    def _stub(self) -> cases_pb2_grpc.CasesStub:
        return cases_pb2_grpc.CasesStub(self._connection.channel)

    async def get_case(self, case_id: str, identity: IdentityContext) -> CaseView:
        try:
            message = await self._stub().GetCase(
                cases_pb2.CaseRequest(case_id=case_id),
                metadata=self._connection.metadata(identity),
                timeout=self._connection.timeout,
            )
        except grpc.aio.AioRpcError as error:
            raise self._translate(error) from error
        return to_case(message)

    async def get_analysis(self, case_id: str, identity: IdentityContext) -> AnalysisView | None:
        try:
            reply = await self._stub().GetAnalysis(
                cases_pb2.CaseRequest(case_id=case_id),
                metadata=self._connection.metadata(identity),
                timeout=self._connection.timeout,
            )
        except grpc.aio.AioRpcError as error:
            raise self._translate(error) from error
        if not reply.found:
            return None
        try:
            return to_analysis(reply.analysis)
        except UnexpectedResponseError as exc:
            raise GatewayUnavailableError(f"{SERVICE} devolvió un análisis con formato inesperado.") from exc

    async def find_related_cases(self, case_id: str, identity: IdentityContext) -> list[RelatedCaseView]:
        """Compara el caso con los casos recientes del mismo usuario obtenidos con `ListCases`."""
        target = await self.get_case(case_id, identity)
        candidates: list[CaseView] = []
        after = ""
        for _ in range(MAX_PAGES):
            try:
                page = await self._stub().ListCases(
                    cases_pb2.ListCasesRequest(page=cases_pb2.PageRequest(first=PAGE_SIZE, after=after)),
                    metadata=self._connection.metadata(identity),
                    timeout=self._connection.timeout,
                )
            except grpc.aio.AioRpcError as error:
                raise GatewayUnavailableError(describe(SERVICE, error)) from error
            candidates.extend(to_case(node) for node in page.nodes)
            if not page.page_info.has_next_page or not page.page_info.end_cursor:
                break
            after = page.page_info.end_cursor
        return find_related(target, candidates)

    @staticmethod
    def _translate(error: grpc.aio.AioRpcError) -> Exception:
        # analysis responde INVALID_ARGUMENT o NOT_FOUND ante ids mal formados o ajenos.
        if status_of(error) in NOT_FOUND_CODES | {grpc.StatusCode.INVALID_ARGUMENT}:
            return CaseNotFoundError("caso")
        return GatewayUnavailableError(describe(SERVICE, error))
