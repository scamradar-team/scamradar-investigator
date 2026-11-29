"""Coincidencias entre casos del mismo usuario: dominio y vendedor declarado normalizados.

Lógica pura, sin red: la usan el cliente gRPC de analysis y los dobles de prueba.
"""

from collections.abc import Iterable

from app.mcp_server.views import CaseView, RelatedCaseView

MAX_RELATED = 10


def normalize_seller(value: str | None) -> str | None:
    """Minúsculas y espacios colapsados; None si queda vacío."""
    normalized = " ".join((value or "").split()).casefold()
    return normalized or None


def _normalize_domain(value: str | None) -> str | None:
    normalized = (value or "").strip().lower().rstrip(".")
    return normalized or None


def find_related(target: CaseView, candidates: Iterable[CaseView], limit: int = MAX_RELATED) -> list[RelatedCaseView]:
    """Casos de `candidates` que comparten dominio o vendedor con `target`, más recientes primero.

    Args:
        target: caso de la investigación (se excluye del resultado).
        candidates: casos del mismo usuario; quien llama garantiza la propiedad.
        limit: máximo de resultados.
    """
    domain, seller = _normalize_domain(target.domain), normalize_seller(target.declared_seller)
    related: list[RelatedCaseView] = []
    for case in candidates:
        if case.case_id == target.case_id:
            continue
        matches: list = []
        if domain and _normalize_domain(case.domain) == domain:
            matches.append("DOMAIN")
        if seller and normalize_seller(case.declared_seller) == seller:
            matches.append("DECLARED_SELLER")
        if matches:
            related.append(RelatedCaseView(case_id=case.case_id, created_at=case.created_at, matches=matches))
    related.sort(key=lambda item: (item.created_at, item.case_id), reverse=True)
    return related[:limit]
