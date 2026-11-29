# app/mcp_server

Servidor MCP (SDK oficial `mcp` 2.x, `MCPServer`) expuesto por Streamable HTTP en `/mcp/`.

## server.py
- `build_mcp_server(gateways)`: crea el `MCPServer` y registra las herramientas.
- `build_mcp_app(server, allowed_hosts)`: aplicación ASGI en modo sin estado con respuestas JSON y
  protección contra DNS rebinding.

## auth.py
- `InternalTokenMiddleware(app, token)`: exige `Authorization: Bearer <token>`; compara en tiempo
  constante y responde 401 sin detalles. Rechaza tokens de menos de 24 caracteres.

## views.py
- Datos que ven las herramientas: `CaseView` (incluye `domain`), `AnalysisView` (puntuación, banda,
  versión de reglas, `activated_rules`, `evidence` con `excerpt`), `ActivatedRuleView`, `EvidenceItem`,
  `RelatedCaseView` (id, fecha y coincidencias), `DomainReport` (sin texto libre ni denunciante) y `ReportDetailView` (estado, `verified`, título y
  descripción recortados como datos no confiables, cantidad de evidencias sin exponerlas).

## gateways.py
- Puertos (Protocol): `CaseGateway.get_case`, `CaseGateway.find_related_cases(case_id, identity)`, `AnalysisGateway.get_analysis` (None si aún no hay
  análisis), `ReportsGateway.find_domain_reports` y `ReportsGateway.get_report_details(report_id, domain)`. Reciben la
  `IdentityContext` del usuario cuando el dato es privado.
- `CaseNotFoundError`, `ReportNotFoundError`, `GatewayUnavailableError`.
- `Unconfigured*Gateway`: se usan si falta el destino gRPC; fallan nombrando la variable que falta.
- `Gateways`: agrupa los cuatro accesos. Los reales los arma `app/grpc_clients/factory.py`.

## Herramientas (`tools/`)

Todas leen la identidad del usuario de la cabecera `x-scamradar-identity` (`read_actor` → `IdentityContext`) y devuelven errores como `ToolError`.

| Herramienta | Archivo | Qué hace |
| --- | --- | --- |
| `get_case(case_id)` | `get_case.py` | Caso del usuario; mismo error si no existe o es ajeno. |
| `get_analysis_evidence(case_id)` | `get_analysis_evidence.py` | Puntuación, versión de reglas y evidencias; `available: false` si no hay análisis. |
| `find_domain_reports(domain)` | `find_domain_reports.py` | Reportes del dominio con conteo por estado (máximo 50); valida que sea un hostname. |
| `find_related_cases(case_id)` | `find_related_cases.py` | Otros casos del mismo usuario con igual dominio o vendedor declarado (máximo 10); solo id, fecha y tipo de coincidencia. |
| `get_report_details(report_id, domain)` | `get_report_details.py` | Detalle de un reporte solo si pertenece a ese dominio; texto libre recortado y marcado como no confiable. |
| `save_investigation_report(investigation_id, report)` | `save_investigation_report.py` | Guarda el informe validado. La llama el ejecutor, no el modelo. |

`related_cases.py`: `find_related(target, candidates, limit)` y `normalize_seller(value)`, lógica pura de coincidencias
(ver `docs/find-related-cases.md`).
`find_domain_reports.normalize_domain(domain)` normaliza el hostname para ambas herramientas de reportes.
