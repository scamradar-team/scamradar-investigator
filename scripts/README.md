# scripts

Comprobaciones controladas con el proveedor real. No forman parte de las pruebas automáticas.

- `check_provider.py`: `python -m scripts.check_provider`. Verifica clave y modelo sin generar texto.
  Código de salida 0 si el proveedor está listo.
- `demo_investigation.py`: `python -m scripts.demo_investigation`. Levanta la app en un puerto local
  con los dobles de `tests/doubles.py`, pide una investigación por REST y muestra el informe que
  produce el modelo real mediante MCP. Consume tokens; requiere `ANTHROPIC_API_KEY`,
  `MCP_INTERNAL_TOKEN` y `BFF_INTERNAL_TOKEN`. No demuestra integración con analysis ni reports.

- `generate_protos.py`: `python -m scripts.generate_protos`. Regenera `app/grpc_clients/generated/`
  desde `protos/` (requiere `grpcio-tools`, en `requirements-dev.txt`).

- `compact_case_bindings.py`: compact_case_bindings(output) escribe el puente de Cases hacia
  enlaces propios cubiertos por pruebas y agrupa anotaciones del .pyi sin quitar sus tipos.
  generate_protos lo invoca después de protoc; no cambia números de campos ni rutas RPC.
