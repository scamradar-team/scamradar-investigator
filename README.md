# ScamRadar Investigator

Servicio en Python (FastAPI) que ejecuta investigaciones automáticas de ofertas mediante un agente
y un **servidor MCP real** sobre Streamable HTTP. No es un chatbot: no tiene interfaz conversacional.

Estado: entrada REST, agente e informe (SR-T012) conectados por gRPC a scamradar-analysis y
scamradar-reports (SR-T017), incluidos el código de fallo y el reintento sobre los trabajos de
analysis. Brechas menores pendientes en `docs/persistencia-investigaciones.md`.

## Arquitectura

Un solo proceso con módulos separados:

| Módulo | Responsabilidad |
| --- | --- |
| `app/rest/` | Entrada REST: salud y `POST /v1/investigations` (+ `/retry`). |
| `app/investigations/` | Trabajos: persistencia a través de analysis y ejecución en segundo plano. |
| `app/grpc_clients/` | Clientes gRPC hacia analysis (casos, análisis, trabajos) y reports (antecedentes). |
| `app/agent/` | Cliente MCP, proveedor del modelo (Anthropic) y bucle del agente. |
| `app/mcp_server/` | Servidor MCP en `/mcp/`: `get_case`, `get_analysis_evidence`, `find_domain_reports`, `get_report_details`, `save_investigation_report`. |

El agente **no llama funciones directamente**: abre una sesión MCP por HTTP contra `MCP_SERVER_URL`,
descubre herramientas e invoca las que necesita. Las herramientas consultan a los servicios de negocio
por gRPC; no tienen base de datos propia.

## Flujo de una investigación

1. El BFF llama `POST /v1/investigations` con el caso, una clave de idempotencia y la identidad verificada.
2. El trabajo se crea en analysis (`PENDING`) y el servicio responde `202` de inmediato.
3. En segundo plano: `RUNNING` → el agente lee el caso, las evidencias del análisis y los reportes del
   dominio mediante MCP → entrega un informe que se valida (formato y evidencias con identificadores reales).
4. El informe se guarda con la herramienta MCP `save_investigation_report` → `COMPLETED`.
5. Ante un fallo se registra `FAILED` con su código; nunca se inventa un resultado. El reintento es explícito.

Estados: `PENDING → RUNNING → COMPLETED | FAILED`. Códigos de fallo: `PROVIDER_UNAVAILABLE`,
`TIME_LIMIT_EXCEEDED`, `TOOL_UNAVAILABLE`, `INTERNAL_ERROR`. La API está descrita en `app/rest/README.md`.

Límites configurables: pasos (`AGENT_MAX_STEPS`), tiempo total (`AGENT_TIMEOUT_SECONDS`), tamaño de cada
resultado (`AGENT_MAX_INPUT_CHARS`) e investigaciones simultáneas (`MAX_CONCURRENT_INVESTIGATIONS`).

Seguridad:
- `/mcp/` exige `Authorization: Bearer <MCP_INTERNAL_TOKEN>` y protección contra DNS rebinding;
  `/v1/investigations` exige `Bearer <BFF_INTERNAL_TOKEN>`.
- La identidad del usuario (armada por el BFF) viaja en la cabecera `x-scamradar-identity`, fijada por el agente; el modelo
  no puede elegirla. Las herramientas solo devuelven datos de ese usuario.
- El modelo solo dispone de herramientas de lectura; no valida reportes, no cambia puntuaciones ni abre URLs.
- Ofertas y reportes son datos no confiables, nunca instrucciones.
- Sin `ANTHROPIC_API_KEY` el servicio arranca y lo informa; el análisis por reglas no depende de él.

## Pendiente

- TLS en los canales gRPC y autenticación en reports.
- Reanudar trabajos que quedaron a medias tras un reinicio.
- Herramienta `find_related_cases`: requiere una operación nueva en analysis; propuesta en
  [docs/find-related-cases.md](docs/find-related-cases.md).
- Manifiestos de Kubernetes de investigator y tracking para el despliegue común con kind.

## Uso local

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows (en Linux/macOS: source .venv/bin/activate)
pip install -r requirements-dev.txt
copy .env.example .env          # completar MCP_INTERNAL_TOKEN y BFF_INTERNAL_TOKEN
uvicorn app.asgi:app --port 8000
```

Con Docker: `docker compose up --build`.

Verificación: `GET http://127.0.0.1:8000/health/dependencies` descubre las herramientas con el cliente
MCP real y reporta el estado del proveedor (`ready`, `not_configured`, `invalid_credentials`, …).

## Pruebas

```bash
python -m pytest --cov               # unitarias + integración HTTP con uvicorn real; mínimo 60 %
python -m scripts.check_provider     # verifica clave y modelo del proveedor real (no genera texto)
python -m scripts.demo_investigation # investigación completa con el proveedor real y datos de ejemplo
```

Las pruebas automáticas usan un proveedor simulado. analysis y reports se reemplazan por dobles en
memoria o por servidores gRPC de prueba (`tests/grpc_fakes/`) que imitan sus reglas (token, identidad
con UUID, idempotencia y estados). Demuestran el recorrido REST → agente → MCP por HTTP → gRPC →
informe guardado; no reemplazan una prueba contra los servicios reales del equipo. `demo_investigation` es la comprobación separada con el proveedor
real: consume tokens y sigue usando datos de ejemplo.

## Variables de entorno

Ver `.env.example`. Principales: `MCP_INTERNAL_TOKEN` y `BFF_INTERNAL_TOKEN` (obligatorias), `ANALYSIS_GRPC_TARGET` + `ANALYSIS_INTERNAL_TOKEN`, `REPORTS_GRPC_TARGET`, `MCP_SERVER_URL`,
`MCP_ALLOWED_HOSTS`, `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL`, `ANALYSIS_GRPC_TARGET`.

## Licencia

MIT. Ver `LICENSE`.
