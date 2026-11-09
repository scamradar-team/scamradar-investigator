# ScamRadar Investigator

Servicio en Python (FastAPI) que ejecuta investigaciones automáticas de ofertas mediante un agente
y un **servidor MCP real** sobre Streamable HTTP. No es un chatbot: no tiene interfaz conversacional.

Estado: esqueleto inicial (SR-T006). El agente completo y el informe llegan en SR-T012.

## Arquitectura

Un solo proceso con tres módulos separados:

| Módulo | Responsabilidad |
| --- | --- |
| `app/rest/` | Entrada REST (hoy: salud y verificación de dependencias). |
| `app/agent/` | Cliente MCP (`McpToolClient`) y proveedor del modelo (`AnthropicProvider`). |
| `app/mcp_server/` | Servidor MCP montado en `/mcp/` con la herramienta `get_case`. |

El agente **no llama funciones directamente**: abre una sesión MCP por HTTP contra `MCP_SERVER_URL`,
descubre herramientas e invoca las que necesita. Las herramientas consultan a los servicios de negocio
por gRPC; no tienen base de datos propia.

Seguridad:
- `/mcp/` exige `Authorization: Bearer <MCP_INTERNAL_TOKEN>` y protección contra DNS rebinding.
- El usuario de la investigación viaja en la cabecera `x-scamradar-actor`, fijada por el agente; el modelo
  no puede elegirlo. `get_case` solo devuelve casos de ese usuario.
- Ofertas y reportes son datos no confiables, nunca instrucciones.
- Sin `ANTHROPIC_API_KEY` el servicio arranca y lo informa; el análisis por reglas no depende de él.

## Pendiente

- Cliente gRPC real hacia `scamradar-analysis` (`Cases`). Hasta tener SR-T003/SR-T004, `get_case`
  responde que la integración no está disponible en lugar de inventar datos.
- Endpoint REST de investigaciones, agente y almacenamiento del informe (SR-T012).

## Uso local

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows (en Linux/macOS: source .venv/bin/activate)
pip install -r requirements-dev.txt
copy .env.example .env          # completar MCP_INTERNAL_TOKEN
uvicorn app.asgi:app --port 8000
```

Con Docker: `docker compose up --build`.

Verificación: `GET http://127.0.0.1:8000/health/dependencies` descubre las herramientas con el cliente
MCP real y reporta el estado del proveedor (`ready`, `not_configured`, `invalid_credentials`, …).

## Pruebas

```bash
python -m pytest --cov          # unitarias + integración HTTP con uvicorn real; mínimo 60 %
python -m scripts.check_provider  # comprobación manual con el proveedor real (requiere clave)
```

Las pruebas automáticas usan un proveedor simulado y un gateway de casos en memoria. Demuestran el
recorrido MCP real (HTTP, descubrimiento, invocación, autorización), no la integración con analysis.

## Variables de entorno

Ver `.env.example`. Principales: `MCP_INTERNAL_TOKEN` (obligatoria), `MCP_SERVER_URL`,
`MCP_ALLOWED_HOSTS`, `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL`, `ANALYSIS_GRPC_TARGET`.

## Licencia

MIT. Ver `LICENSE`.
