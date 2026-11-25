# app/rest

Entrada REST. La consume el BFF; ver `scamradar-bff/docs/integration.md`.

## health.py
- `GET /health`: liveness.
- `GET /health/dependencies` → `DependencyStatus`: lista las herramientas con el cliente MCP real y
  verifica el proveedor. No ejecuta herramientas ni genera texto.

## investigations.py
Requiere `Authorization: Bearer <BFF_INTERNAL_TOKEN>` (`require_bff`).

| Método y ruta | Cuerpo | Respuesta |
| --- | --- | --- |
| `POST /v1/investigations` | `{ caseId, idempotencyKey, identity }` | `202` + `Investigation` |
| `POST /v1/investigations/{id}/retry` | `{ idempotencyKey, identity }` | `202` + `Investigation` |

`identity` = `{ subjectId, role, correlationId, authVersion: 1 }`, armado por el BFF desde el JWT.
`Investigation` = `{ id, caseId, status, attempt, createdAt, updatedAt, failureCode, report }`.
La respuesta no espera al agente; el estado se consulta a través del BFF y analysis.
Repetir la misma `idempotencyKey` devuelve el mismo trabajo y su estado actual sin duplicarlo,
también para reintentos ya aceptados. Las fechas proceden de analysis.

## errors.py
- `register_error_handlers(app)`: respuestas `{ "error": { "code", "retryable" } }`.

| Código | HTTP | Cuándo |
| --- | --- | --- |
| `UNAUTHENTICATED` | 401 | Falta el token del BFF o es incorrecto. |
| `BAD_USER_INPUT` | 400 | Cuerpo inválido o con campos desconocidos. |
| `NOT_FOUND` | 404 | Caso o investigación inexistente o de otro usuario. |
| `CONFLICT` | 409 | Clave reutilizada con otro caso, o reintento de un trabajo que no está `FAILED` o ya agotó sus intentos. |
| `SERVICE_UNAVAILABLE` | 503 (`retryable`) | analysis no disponible para persistir el trabajo. |
