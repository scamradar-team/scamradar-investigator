"""`ListCases` de prueba: como analysis, solo casos del sujeto, del más reciente al más antiguo."""

import grpc

from app.grpc_clients.generated import cases_pb2


def list_cases_page(cases: dict, subject: str, request, context: grpc.ServicerContext) -> cases_pb2.CaseConnection:
    """Pagina con un cursor de desplazamiento simple; analysis usa cursores firmados, igual de opacos."""
    first = request.page.first if request.page.HasField("first") else 20
    if not 1 <= first <= 100:
        context.abort(grpc.StatusCode.INVALID_ARGUMENT, "first debe estar entre 1 y 100.")
    own = sorted((case for owner, case in cases.values() if owner == subject),
                 key=lambda case: (case.created_at, case.id), reverse=True)
    offset = int(request.page.after or 0)
    nodes = own[offset:offset + first]
    has_next = offset + first < len(own)
    end_cursor = str(offset + len(nodes)) if has_next else ""
    return cases_pb2.CaseConnection(nodes=nodes, page_info=cases_pb2.PageInfo(end_cursor=end_cursor, has_next_page=has_next))
