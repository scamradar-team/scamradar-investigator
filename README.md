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
| `app/agent/` | Cliente MCP, proveedor del modelo (Gemini por defecto, Anthropic opcional) y bucle del agente. |
| `app/mcp_server/` | Servidor MCP en `/mcp/`: `get_case`, `get_analysis_evidence`, `find_domain_reports`, `get_report_details`, `find_related_cases`, `save_investigation_report`. |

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
- Sin la clave del proveedor seleccionado el servicio arranca y lo informa; el análisis por reglas no depende de él.

## Pendiente

- TLS en los canales gRPC y autenticación en reports.
- Reanudar trabajos que quedaron a medias tras un reinicio.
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
python -m scripts.check_provider     # verifica clave y modelo seleccionados (no genera texto)
python -m scripts.demo_investigation # investigación completa con el proveedor real y datos de ejemplo
```

Las pruebas automáticas usan un proveedor simulado. analysis y reports se reemplazan por dobles en
memoria o por servidores gRPC de prueba (`tests/grpc_fakes/`) que imitan sus reglas (token, identidad
con UUID, idempotencia y estados). Demuestran el recorrido REST → agente → MCP por HTTP → gRPC →
informe guardado; no reemplazan una prueba contra los servicios reales del equipo. `demo_investigation` es la comprobación separada con el proveedor
real: consume tokens y sigue usando datos de ejemplo.

## Verificación reproducible con Docker

```sh
docker build -f Dockerfile.test -t scamradar-investigator:verification .
docker run --rm --network none -e GEMINI_API_KEY= -e ANTHROPIC_API_KEY= scamradar-investigator:verification
```

`Dockerfile.test` incluye las dependencias de desarrollo, scripts y pruebas; su
`.dockerignore` específico excluye claves y archivos `.env`. Ejecuta pytest con
cobertura mínima del 60 % como usuario sin privilegios, sin montar datos del host.
La red deshabilitada permite los servidores locales de prueba y evita llamadas
externas. La medición incluye toda la lógica de `app`, incluida la entrada ASGI;
solo se excluyen los enlaces protobuf generados.

Para la comprobación separada del proveedor real, preparar fuera del repositorio
un archivo `0600` con `LLM_PROVIDER=gemini`, `GEMINI_API_KEY` y
`GEMINI_MODEL=gemini-3.5-flash-lite`. Asignar su ruta a
`PROVIDER_ENV_FILE` y ejecutar:

```sh
docker run --rm --env-file "$PROVIDER_ENV_FILE" scamradar-investigator:verification \
  python -m scripts.check_provider
docker run --rm --env-file "$PROVIDER_ENV_FILE" scamradar-investigator:verification \
  python -m scripts.demo_investigation
```

La clave la configura el operador y no debe compartirse en chats, registros ni Git.
La primera comprueba acceso al modelo sin generar texto. La segunda consume
tokens con datos sintéticos, tokens internos efímeros y backend simulado; usa MCP
real por HTTP local. El resumen no imprime la clave ni el texto del modelo.
No es evidencia de servicios de negocio reales. Los límites y resultados están en
[tests/quality-verification.md](tests/quality-verification.md).

## Variables de entorno

Ver `.env.example`. Principales: `MCP_INTERNAL_TOKEN` y `BFF_INTERNAL_TOKEN` (obligatorias), `ANALYSIS_GRPC_TARGET` + `ANALYSIS_INTERNAL_TOKEN`, `REPORTS_GRPC_TARGET`, `MCP_SERVER_URL`,
`MCP_ALLOWED_HOSTS`, `LLM_PROVIDER`, `GEMINI_API_KEY` y `GEMINI_MODEL`.
`LLM_PROVIDER=anthropic` permite usar explícitamente `ANTHROPIC_API_KEY` y
`ANTHROPIC_MODEL`; no hay respaldo automático entre proveedores.

## Licencia

MIT. Ver `LICENSE`.
