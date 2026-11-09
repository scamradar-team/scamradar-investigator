# tests

Pruebas con `pytest` (plugin de `anyio` para código asíncrono). Ejecutar: `python -m pytest --cov`.

| Archivo | Qué prueba |
| --- | --- |
| `conftest.py` | `InMemoryCaseGateway` y `FakeProvider` (dobles), `make_settings()` y el fixture `live_server`, que levanta la app con **uvicorn real** en un puerto libre. |
| `unit/test_get_case_tool.py` | Esquema tipado de `get_case` y error sin usuario (cliente MCP en proceso). |
| `unit/test_provider.py` | Estados del proveedor con un cliente Anthropic simulado; la clave no aparece en mensajes. |
| `unit/test_config_and_auth.py` | Validación de configuración y del token interno. |
| `unit/test_health.py` | Salud y estado degradado. |
| `integration/test_mcp_http.py` | Descubrimiento e invocación por **Streamable HTTP real**, autorización por usuario, validación y 401 sin token. |

Los dobles no demuestran la integración con analysis ni con el proveedor real; para el proveedor
existe la comprobación manual `scripts/check_provider.py`.
