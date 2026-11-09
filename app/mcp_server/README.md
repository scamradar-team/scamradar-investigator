# app/mcp_server

Servidor MCP (SDK oficial `mcp` 2.x, `MCPServer`) expuesto por Streamable HTTP en `/mcp/`.

## server.py
- `build_mcp_server(case_gateway)`: crea el `MCPServer` y registra las herramientas.
- `build_mcp_app(server, allowed_hosts)`: aplicación ASGI en modo sin estado con respuestas JSON y
  protección contra DNS rebinding.

## auth.py
- `InternalTokenMiddleware(app, token)`: exige `Authorization: Bearer <token>`; compara en tiempo
  constante y responde 401 sin detalles. Rechaza tokens de menos de 24 caracteres.

## gateways.py
- `CaseView`: datos mínimos de un caso (texto, enlace y vendedor declarados, fecha).
- `CaseGateway` (Protocol): `get_case(case_id, owner_user_id)`.
- `CaseNotFoundError`, `GatewayUnavailableError`.
- `UnconfiguredCaseGateway`: implementación actual; falla indicando que falta SR-T003/SR-T004.

## tools/get_case.py
- `register_get_case(server, gateway)`: registra `get_case(case_id) -> CaseView`.
  - Valida `case_id` (`[A-Za-z0-9_-]{1,64}`).
  - `read_actor(ctx)`: toma el usuario de la cabecera `x-scamradar-actor`.
  - Errores como `ToolError`: caso inexistente o ajeno (mismo mensaje), integración no disponible.
- `ACTOR_HEADER`: nombre de la cabecera.

Herramientas previstas en próximas tareas: `get_analysis_evidence`, `find_domain_reports`,
`get_report_details`, `find_related_cases`, `save_investigation_report`.
