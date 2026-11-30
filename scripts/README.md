# scripts

Comprobaciones controladas con el proveedor real. No forman parte de las pruebas automáticas.

- `check_provider.py`: `python -m scripts.check_provider`. Verifica clave y modelo sin generar texto.
  Con Gemini requiere `GEMINI_API_KEY` y acepta `GEMINI_MODEL`;
  `LLM_PROVIDER` selecciona el proveedor (Gemini por defecto). genera
  tokens internos temporales sin usar servicios de negocio. Plazo total de 45 s y
  mensajes saneados ante errores. Código de salida 0 si el proveedor está listo.
- `demo_investigation.py`: `python -m scripts.demo_investigation`. Hace una llamada al proveedor
  real desde la app local, que expone el MCP por HTTP real. El backend de casos, análisis, reports
  e investigaciones es `InMemoryBackend` de `tests/doubles.py`; sus datos y evidencia son sintéticos.
  Consume tokens; usa la clave y el modelo del proveedor seleccionado. Genera tokens
  internos efímeros para esta ejecución, por lo que no requiere copiar credenciales de la app.
  Limita inicio (10 s), petición REST (10 s), espera de investigación (75 s), duración total (100 s)
  y cierre (5 s). Solo imprime estado, modelo e identificadores; omite el texto del modelo.
  No demuestra integración con los servicios reales de analysis ni reports.

- `generate_protos.py`: `python -m scripts.generate_protos`. Regenera `app/grpc_clients/generated/`
  desde `protos/` (requiere `grpcio-tools`, en `requirements-dev.txt`).

- `compact_case_bindings.py`: compact_case_bindings(output) escribe el puente de Cases hacia
  enlaces propios cubiertos por pruebas y agrupa anotaciones del .pyi sin quitar sus tipos.
  generate_protos lo invoca después de protoc; no cambia números de campos ni rutas RPC.

Ambas entradas usan `build_provider(settings)`, igual que la aplicación. El operador
puede usar la clave sin compartirla: los comandos Docker del README raíz aceptan un
archivo privado externo. `check_provider` solo consulta metadatos; un resultado
ready no garantiza cuota para generar. Solo un demo completado aporta esa evidencia.
Con `LLM_PROVIDER=anthropic` se conservan las variables Anthropic explícitas.
