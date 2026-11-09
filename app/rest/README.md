# app/rest

Entrada REST (la consume el BFF).

## health.py
- `GET /health`: liveness.
- `GET /health/dependencies` → `DependencyStatus`: abre una sesión con el cliente MCP real, lista las
  herramientas y verifica el proveedor. `status` es `ok` solo si ambos están disponibles. No ejecuta
  herramientas ni genera texto.

El endpoint para crear y consultar investigaciones llega en SR-T012.
