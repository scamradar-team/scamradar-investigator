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
| Reintentar | `RetryInvestigationJob` + `StartInvestigationJob` | `POST /v1/investigations/{id}/retry` verifica que el trabajo esté FAILED y que `attempt_count < max_attempts` (3 por defecto); persiste la clave y responde `202` con el mismo id y su estado actual; solo encola PENDING. Con clave nueva, sin intentos disponibles o fuera de FAILED → `409 CONFLICT`. |

Correspondencia con la `Investigation` del BFF: `id` ← `id`, `caseId` ← `case_id`, `attempt` ← `attempt_count`
(PENDING muestra el próximo intento; los demás, el actual), `failureCode` ← `failure_code` (solo en FAILED), `report` ← `result_json` (solo en COMPLETED).

Los antecedentes se consultan directamente a scamradar-reports (`ListReportHistory`), no a través de analysis.

## Fechas, concurrencia e idempotencia

InvestigationJob incluye created_at y updated_at persistidos en UTC. El cliente los conserva;
si faltan o no contienen zona horaria, rechaza la respuesta en lugar de inventar fechas.

RetryInvestigationJob(job_id, idempotency_key) acepta el reintento atómicamente y devuelve
el estado persistido. La misma clave devuelve el mismo trabajo y estado actual durante PENDING,
RUNNING o COMPLETED, sin un intento adicional. Una clave nueva solo admite FAILED con intentos
restantes. El cliente programa ejecución solo si recibe PENDING. Start toma exclusivamente
PENDING; attempt_count aumenta entonces. En la presentación, un PENDING muestra el próximo
intento (attempt_count + 1), mientras RUNNING y los estados terminales muestran el actual.

Análisis garantiza un único trabajo activo por caso mediante índice único parcial. Mantiene
separadas las claves por usuario y operación; reutilizar una clave de reintento con otro trabajo
produce conflicto. Actualizar ambos servicios antes de habilitar reintentos con este contrato.

## Otros pendientes

- Canales gRPC sin TLS (igual que el resto del equipo hoy); acordar certificados.
- Reports no exige autenticación en `ListReportHistory`.
- Trabajos que quedaron `RUNNING` tras un reinicio del investigador no se reanudan.
