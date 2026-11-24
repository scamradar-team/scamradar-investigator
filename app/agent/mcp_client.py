"""Cliente MCP del agente: se conecta al endpoint Streamable HTTP real del servidor."""

from contextlib import AsyncExitStack
from typing import Any

import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client

from app.identity import IDENTITY_HEADER, IdentityContext, encode_identity


class McpToolError(Exception):
    """Una herramienta MCP respondió con error (por ejemplo, caso no autorizado)."""


class McpToolClient:
    """Sesión MCP de una investigación.

    Cada sesión fija la identidad del usuario de la investigación en la cabecera
    `x-scamradar-identity`; el modelo no puede cambiarla. Uso:

        async with McpToolClient(url, token, identity) as tools:
            names = await tools.list_tool_names()
            case = await tools.call_tool("get_case", {"case_id": "c1"})
    """

    def __init__(self, url: str, token: str, identity: IdentityContext, timeout_seconds: float = 10.0) -> None:
        self._url = url
        self._headers = {"Authorization": f"Bearer {token}", IDENTITY_HEADER: encode_identity(identity)}
        self._timeout = timeout_seconds
        self._stack: AsyncExitStack | None = None
        self._client: Client | None = None

    async def __aenter__(self) -> "McpToolClient":
        self._stack = AsyncExitStack()
        http = await self._stack.enter_async_context(
            httpx2.AsyncClient(headers=self._headers, timeout=self._timeout)
        )
        transport = streamable_http_client(self._url, http_client=http)
        self._client = await self._stack.enter_async_context(Client(transport, read_timeout_seconds=self._timeout))
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        if self._stack:
            await self._stack.aclose()
        self._stack = None
        self._client = None

    def _require(self) -> Client:
        if self._client is None:
            raise RuntimeError("La sesión MCP no está abierta.")
        return self._client

    async def list_tools(self) -> list[dict[str, Any]]:
        """Herramientas descubiertas: nombre, descripción y esquema de entrada."""
        result = await self._require().list_tools()
        return [
            {"name": tool.name, "description": tool.description or "", "input_schema": tool.input_schema}
            for tool in result.tools
        ]

    async def list_tool_names(self) -> list[str]:
        return [tool["name"] for tool in await self.list_tools()]

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Invoca una herramienta y devuelve su resultado estructurado.

        Raises:
            McpToolError: si la herramienta respondió con error.
        """
        result = await self._require().call_tool(name, arguments)
        if result.is_error:
            texts = [getattr(block, "text", "") for block in result.content]
            raise McpToolError(" ".join(t for t in texts if t) or f"La herramienta {name} falló.")
        return dict(result.structured_content or {})
