"""Protección del endpoint MCP interno con un token compartido (Bearer)."""

import hmac

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send


class InternalTokenMiddleware:
    """Middleware ASGI que exige `Authorization: Bearer <token>` en cada petición HTTP.

    Compara en tiempo constante y responde 401 sin revelar el motivo exacto.
    """

    def __init__(self, app: ASGIApp, token: str) -> None:
        if len(token) < 24:
            raise ValueError("El token interno de MCP debe tener al menos 24 caracteres.")
        self._app = app
        self._expected = f"Bearer {token}".encode()

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return
        headers = dict(scope.get("headers") or [])
        provided = headers.get(b"authorization", b"")
        if not hmac.compare_digest(provided, self._expected):
            response = JSONResponse({"detail": "No autorizado."}, status_code=401)
            await response(scope, receive, send)
            return
        await self._app(scope, receive, send)
