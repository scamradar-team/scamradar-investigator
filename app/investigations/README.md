# app/investigations

Trabajos de investigación: modelos, persistencia (a través de analysis) y ejecución en segundo plano.

## models.py
- `ApiModel`: base de los modelos REST (JSON en camelCase, sin campos desconocidos).
- `InvestigationStatus` (`PENDING`, `RUNNING`, `COMPLETED`, `FAILED`) y `FailureCode`
  (`PROVIDER_UNAVAILABLE`, `TIME_LIMIT_EXCEEDED`, `TOOL_UNAVAILABLE`, `INTERNAL_ERROR`).
- `IdentityContext`: se reexporta desde `app/identity.py` (identidad que envía el BFF).
- `InvestigationReport` y `EvidenceReference`: informe estructurado con límites de tamaño.
- `Investigation`: trabajo tal como lo proyecta el BFF.
- `StartInvestigationRequest`, `RetryInvestigationRequest`: cuerpos de la entrada REST.

## gateway.py
- `InvestigationGateway` (Protocol): `create`, `retry`, `mark_running`, `complete`, `fail`; todas reciben
  la identidad del usuario. `create` devuelve `(investigación, ejecutar)`: `ejecutar` es True si sigue PENDING.
  Implementación real: `app/grpc_clients/analysis_investigations.py`.
- Errores: `InvestigationNotFoundError`, `InvestigationConflictError`, `PersistenceUnavailableError`.
- `UnconfiguredInvestigationGateway`: se usa si falta `ANALYSIS_GRPC_TARGET`; siempre lanza
  `PersistenceUnavailableError`. No guarda nada en memoria.

## service.py
- `InvestigationService(gateway, runner)`:
  - `start(request)`: crea el trabajo (o devuelve el existente para la misma clave) y lo encola solo si es nuevo.
  - `retry(investigation_id, request)`: reintenta un trabajo `FAILED` y lo encola.

## runner.py
- `InvestigationRunner(gateway, provider, session_factory, limits, timeout_seconds, max_concurrent)`:
  - `schedule(investigation, subject_id)`: encola sin bloquear; limita la concurrencia.
  - Antes de ejecutar marca el trabajo `RUNNING`; si otro proceso ya lo tomó, lo descarta sin
    registrar fallo, y si analysis no responde lo deja `PENDING`.
  - `run(investigation, identity)`: abre la sesión MCP del usuario, ejecuta el agente con límite de
    tiempo y guarda el informe llamando a la herramienta MCP `save_investigation_report`.
    Devuelve `None` o el `FailureCode`.
  - `wait_idle()`: espera los trabajos en curso (apagado ordenado y pruebas).
- Clasificación de fallos: tiempo agotado → `TIME_LIMIT_EXCEEDED`; proveedor sin clave o con error →
  `PROVIDER_UNAVAILABLE`; MCP inalcanzable, caso ilegible o guardado fallido → `TOOL_UNAVAILABLE`;
  resto → `INTERNAL_ERROR`. El detalle queda solo en los registros.
