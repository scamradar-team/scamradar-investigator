# Integración con scamradar-analysis: investigaciones

Estado al 24/11/2026 (SR-T017), alineado con los cambios de analysis del 23–24/11. El investigador no tiene base propia: guarda trabajos e informes en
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
| Aceptar | `CreateInvestigationJob(idempotency_key, request_payload_json, case_id)` | analysis verifica que el caso sea del usuario (si no, `404 NOT_FOUND` sin crear nada). Payload `{"kind":"investigation"}`. Misma clave y caso → mismo trabajo; misma clave con otro caso → `409 CONFLICT`. |
| Tomar el trabajo | `StartInvestigationJob` | Pasa a RUNNING y suma `attempt_count`. Solo desde PENDING o FAILED con intentos disponibles; si otro proceso ya lo tomó, la ejecución se descarta sin marcar fallo. |
| Leer el caso y el análisis | `GetCase`, `GetAnalysis` | Herramientas MCP `get_case` y `get_analysis_evidence`. |
| Guardar el informe | `CompleteInvestigationJob(result_json, evidence_references)` | Lo invoca la herramienta MCP `save_investigation_report`. Repetirlo no duplica. |
| Registrar un fallo | `FailInvestigationJob(job_id, failure_code)` | Solo desde RUNNING; guarda el código del contrato. |
| Reintentar | `GetInvestigationJob` + `StartInvestigationJob` | `POST /v1/investigations/{id}/retry` verifica que el trabajo esté FAILED y que `attempt_count < max_attempts` (3 por defecto); responde `202` con el mismo id, `PENDING` y `attempt + 1`, y lo vuelve a encolar. Sin intentos disponibles o fuera de FAILED → `409 CONFLICT`. |

Correspondencia con la `Investigation` del BFF: `id` ← `id`, `caseId` ← `case_id`, `attempt` ← `attempt_count`
(mínimo 1), `failureCode` ← `failure_code` (solo en FAILED), `report` ← `result_json` (solo en COMPLETED).

Los antecedentes se consultan directamente a scamradar-reports (`ListReportHistory`), no a través de analysis.

## Brechas pendientes en analysis

| Falta | Qué hace hoy el investigador | Propuesta |
| --- | --- | --- |
| `created_at` / `updated_at` en `InvestigationJob` | Informa la hora de la respuesta. | Exponer los campos que ya existen en la tabla (UTC, RFC 3339). |
| Un trabajo activo por caso | No se garantiza: dos claves distintas crean dos trabajos del mismo caso. | Rechazar con `ALREADY_EXISTS` al crear si el caso tiene uno PENDING o RUNNING. |
| Idempotencia del reintento | analysis no guarda la clave del reintento: repetir `/retry` mientras corre responde `409`. | Aceptable para v1; documentado. |

## Otros pendientes

- Canales gRPC sin TLS (igual que el resto del equipo hoy); acordar certificados.
- Reports no exige autenticación en `ListReportHistory`.
- Trabajos que quedaron `RUNNING` tras un reinicio del investigador no se reanudan.
