# Integración con scamradar-analysis: investigaciones

Estado al 23/11/2026 (SR-T017). El investigador no tiene base propia: guarda trabajos e informes en
analysis mediante el servicio gRPC `scamradar.cases.v1.Cases` (`protos/cases.proto`).
Implementación: `app/grpc_clients/analysis_investigations.py`.

## Autenticación de cada llamada

| Metadato | Valor |
| --- | --- |
| `x-internal-token` | `ANALYSIS_INTERNAL_TOKEN` (igual a `INTERNAL_AUTH_TOKEN` de analysis). |
| `x-scamradar-identity` | Identidad del usuario en JSON: `{subjectId, role, correlationId, authVersion: 1}`. analysis exige que `subjectId` y `correlationId` sean UUID. |

La identidad la arma el BFF y llega en el cuerpo de `POST /v1/investigations`; el investigador la
propaga sin cambios a la sesión MCP y a analysis. El modelo nunca la ve ni la elige.

## Cómo se usa cada operación

| Paso | Operación de analysis | Notas |
| --- | --- | --- |
| Verificar el caso | `GetCase` | Antes de crear el trabajo: un caso ajeno responde `404 NOT_FOUND` sin crear nada. |
| Aceptar | `CreateInvestigationJob(idempotency_key, request_payload_json)` | Payload `{"kind":"investigation","caseId":…}`. Misma clave y caso → mismo trabajo; misma clave con otro caso → `409 CONFLICT`. |
| Tomar el trabajo | `StartInvestigationJob` | Solo pasa de `PENDING`; si otro proceso ya lo tomó, la ejecución se descarta sin marcar fallo. |
| Leer el caso y el análisis | `GetCase`, `GetAnalysis` | Herramientas MCP `get_case` y `get_analysis_evidence`. |
| Guardar el informe | `CompleteInvestigationJob(result_json, evidence_references)` | Lo invoca la herramienta MCP `save_investigation_report`. Repetirlo no duplica. |
| Registrar un fallo | `FailInvestigationJob` | |
| Consultar para el reintento | `GetInvestigationJob` | |

Los antecedentes se consultan directamente a scamradar-reports (`ListReportHistory`), no a través de analysis.

## Brechas pendientes en analysis (coordinar con la Persona B)

El BFF (`src/investigations/validation.ts`) exige campos que analysis todavía no guarda. Mientras tanto:

| Falta en analysis | Qué hace hoy el investigador | Propuesta |
| --- | --- | --- |
| Reintento (`FAILED → PENDING`, mismo id, `attempt + 1`) | `POST /v1/investigations/{id}/retry` responde `503 SERVICE_UNAVAILABLE` (o `409` si no está en FAILED). | `RetryInvestigationJob(job_id, idempotency_key)`. |
| Código de fallo | Lo registra solo en sus logs; un trabajo `FAILED` se informa como `INTERNAL_ERROR`. | Campo `failure_code` en `FailInvestigationJob` y en `InvestigationJob`. |
| `created_at` / `updated_at` en `InvestigationJob` | Informa la hora de la respuesta. | Agregar ambos campos (UTC, RFC 3339). |
| `attempt` | Siempre `1`. | Agregar el campo. |
| Un trabajo activo por caso | No se garantiza: dos claves distintas crean dos trabajos del mismo caso. | Restricción en analysis al crear. |
| Consulta de la investigación por el BFF (`investigation(id)`) | No aplica al investigador. | El BFF puede usar `GetInvestigationJob` y mapear `result_json`. |

Con esos cambios, el investigador solo necesita actualizar `app/grpc_clients/mapping.py` y la
operación `retry`.

## Otros pendientes

- Canales gRPC sin TLS (igual que el resto del equipo hoy); acordar certificados.
- Reports no exige autenticación en `ListReportHistory`.
- Trabajos que quedaron `RUNNING` tras un reinicio del investigador no se reanudan.
