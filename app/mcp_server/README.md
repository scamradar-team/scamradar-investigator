# app/mcp_server

Servidor MCP (SDK oficial `mcp` 2.x, `MCPServer`) expuesto por Streamable HTTP en `/mcp/`.

## server.py
- `build_mcp_server(gateways)`: crea el `MCPServer` y registra las herramientas.
- `build_mcp_app(server, allowed_hosts)`: aplicación ASGI en modo sin estado con respuestas JSON y
  protección contra DNS rebinding.

## auth.py
- `InternalTokenMiddleware(app, token)`: exige `Authorization: Bearer <token>`; compara en tiempo
  constante y responde 401 sin detalles. Rechaza tokens de menos de 24 caracteres.

## gateways.py
- Vistas: `CaseView`, `AnalysisView` + `EvidenceItem`, `DomainReport`.
- Puertos (Protocol): `CaseGateway.get_case`, `AnalysisGateway.get_analysis` (None si aún no hay
  análisis), `ReportsGateway.find_domain_reports`.
- `CaseNotFoundError`, `GatewayUnavailableError`.
- `Unconfigured*Gateway`: implementaciones actuales; fallan de forma explícita hasta integrar gRPC (SR-T017).
- `Gateways`: agrupa los cuatro accesos (casos, análisis, reportes e investigaciones).

## Herramientas (`tools/`)

Todas toman el usuario de la cabecera `x-scamradar-actor` (`read_actor`) y devuelven errores como `ToolError`.

| Herramienta | Archivo | Qué hace |
| --- | --- | --- |
| `get_case(case_id)` | `get_case.py` | Caso del usuario; mismo error si no existe o es ajeno. |
| `get_analysis_evidence(case_id)` | `get_analysis_evidence.py` | Puntuación, versión de reglas y evidencias; `available: false` si no hay análisis. |
| `find_domain_reports(domain)` | `find_domain_reports.py` | Reportes del dominio con conteo por estado (máximo 50); valida que sea un hostname. |
| `save_investigation_report(investigation_id, report)` | `save_investigation_report.py` | Guarda el informe validado. La llama el ejecutor, no el modelo. |

Pendientes: `get_report_details` y `find_related_cases`.
