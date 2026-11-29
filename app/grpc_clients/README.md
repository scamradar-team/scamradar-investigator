# app/grpc_clients

Clientes gRPC hacia scamradar-analysis y scamradar-reports. Implementan los puertos de
`app/mcp_server/gateways.py` y `app/investigations/gateway.py`. Detalle de la integración y de las
brechas con analysis: `docs/persistencia-investigaciones.md`.

| Archivo | Contenido |
| --- | --- |
| `connection.py` | `GrpcConnection(target, timeout_seconds, internal_token?)`: canal `grpc.aio` creado en el primer uso, `metadata(identity?)` (token interno + identidad JSON) y `close()`. `describe(service, error)` arma mensajes seguros (sin detalles internos). `NOT_FOUND_CODES`, `CONFLICT_CODES`. |
| `analysis_cases.py` | `AnalysisCasesClient`: `get_case` y `get_analysis` (`Cases.GetCase`, `Cases.GetAnalysis`); `find_related_cases` recorre `Cases.ListCases` (hasta 5 páginas de 100 casos propios) y aplica `related_cases.find_related`. `NOT_FOUND`, `PERMISSION_DENIED` o `INVALID_ARGUMENT` → `CaseNotFoundError`; resto → `GatewayUnavailableError`. |
| `analysis_investigations.py` | `AnalysisInvestigationGateway(connection)`: `create` (envía `case_id`), `retry` (FAILED con intentos disponibles → se vuelve a encolar), `mark_running`, `complete`, `fail` (envía `failure_code`) sobre `*InvestigationJob`. `NOT_FOUND`/`PERMISSION_DENIED` → no encontrada; `ALREADY_EXISTS`/`FAILED_PRECONDITION` → conflicto; resto → no disponible. |
| `reports.py` | `ReportsGrpcClient.find_domain_reports(domain)`: `Reports.ListReportHistory` (primera página, 50). `get_report_details(report_id, domain)`: `Reports.GetReportDetail`; NOT_FOUND o id inválido → `ReportNotFoundError`, y rechaza un reporte distinto al pedido. |
| `mapping.py` | Conversión de mensajes a `CaseView`, `AnalysisView`, `DomainReport`, `ReportDetailView` (`to_report_detail`, recorta el texto a `MAX_REPORT_TEXT`) e `Investigation` (`attempt_count`, `failure_code`, fechas persistidas); `job_payload()`, `report_json(report)`. Lanza `UnexpectedResponseError` ante formatos inesperados. |
| `factory.py` | `build_service_connections(settings)` → `ServiceConnections` (accesos + conexiones a cerrar). Usa clientes reales solo para los destinos configurados. |
| `generated/` | Código generado desde `protos/` con `python -m scripts.generate_protos`. No se edita. |

- `case_bindings.py`: CasesStub(channel), CasesServicer y add_CasesServicer_to_server(servicer,
  server) construyen enlaces unarios desde el descriptor oficial de Cases. Es lógica propia
  incluida en cobertura; el puente generado la reexporta. Incluye RetryInvestigationJob.
- `analysis_investigations.py`: retry valida el tipo de trabajo y llama al Retry persistente
  con su clave. Solo programa PENDING; no modifica estados ni fechas localmente.
