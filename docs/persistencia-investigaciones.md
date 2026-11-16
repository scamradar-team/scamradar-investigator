# Propuesta: persistencia de investigaciones en scamradar-analysis

> Estado: **propuesta pendiente de acuerdo** con el responsable de scamradar-analysis.
> El investigador no tiene base propia; hasta que analysis exponga estas operaciones,
> `POST /v1/investigations` responde `503 SERVICE_UNAVAILABLE` y `get_case` no devuelve datos reales.

Sigue lo definido en `scamradar-bff/docs/integration.md` y `contracts/schema/investigations.graphql`.
En el código corresponde a los puertos `InvestigationGateway` (`app/investigations/gateway.py`) y
`CaseGateway` / `AnalysisGateway` (`app/mcp_server/gateways.py`).

## Operaciones gRPC que necesita el investigador

Paquete sugerido: `scamradar.cases.v1`. Todas reciben el contexto de identidad (`subject_id`,
`role`, `correlation_id`, `auth_version`) y analysis valida la propiedad del caso.

| Operación | Entrada | Resultado | Reglas |
| --- | --- | --- | --- |
| `GetCase` | `case_id` | texto de la oferta, enlace, vendedor declarado, fecha | `NOT_FOUND` si no existe o es de otro sujeto. |
| `GetAnalysis` | `case_id` | puntuación, versión de reglas, evidencias con `evidence_id` | Ausencia de análisis ≠ `NOT_FOUND` (respuesta vacía). |
| `CreateInvestigation` | `case_id`, `idempotency_key` | `Investigation` + si fue creada | Estado inicial `PENDING`, `attempt = 1`. |
| `RetryInvestigation` | `investigation_id`, `idempotency_key` | `Investigation` + si fue aceptada | Solo desde `FAILED`; vuelve a `PENDING` y `attempt + 1`. |
| `MarkInvestigationRunning` | `investigation_id` | — | `PENDING → RUNNING`. |
| `SaveInvestigationReport` | `investigation_id`, informe | — | `RUNNING → COMPLETED`; repetirlo no duplica el informe. |
| `FailInvestigation` | `investigation_id`, `failure_code` | — | `→ FAILED`; sin informe. |
| `GetInvestigation` | `investigation_id` | `Investigation` | La usa el BFF para la consulta periódica. |

## Reglas de idempotencia (las aplica analysis al persistir)

- Clave única por sujeto, operación y `idempotency_key`. Repetir la misma solicitud devuelve el
  mismo trabajo; la misma clave con otros datos produce `CONFLICT` (`ABORTED` en gRPC).
- Un solo trabajo activo (`PENDING` o `RUNNING`) por caso; otro intento produce `CONFLICT`.

## Datos

`Investigation`: `id`, `case_id`, `status` (`PENDING | RUNNING | COMPLETED | FAILED`), `attempt`,
`created_at`, `updated_at` (UTC, RFC 3339), `failure_code` (solo en `FAILED`:
`PROVIDER_UNAVAILABLE | TIME_LIMIT_EXCEEDED | TOOL_UNAVAILABLE | INTERNAL_ERROR`) y `report`
(solo en `COMPLETED`).

`report`: `summary`, `evidence[] { source, evidence_id, description }`, `contradictions[]`,
`missing_information[]`, `recommended_checks[]`.

## Pendiente del lado del investigador

- Al reiniciar el proceso, los trabajos que quedaron en `PENDING` o `RUNNING` no se reanudan.
  Propuesta: que analysis marque como `FAILED (INTERNAL_ERROR)` los trabajos `RUNNING` más antiguos
  que el límite de tiempo, o exponga una consulta para que el investigador los recupere al arrancar.
- Autenticación entre servicios (token interno o mTLS), por acordar con todo el equipo.
