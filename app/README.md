# app

Código del servicio.

| Archivo / carpeta | Contenido |
| --- | --- |
| `config.py` | `Settings` (pydantic-settings): variables de entorno; secretos como `SecretStr`. `get_settings()` las lee una vez. |
| `main.py` | `create_app(settings?, case_gateway?, provider?)`: arma FastAPI, monta el servidor MCP en `/mcp` detrás del token interno e inicia su `session_manager` en el ciclo de vida. Los parámetros permiten inyectar dobles en pruebas. |
| `asgi.py` | `app` para uvicorn (`uvicorn app.asgi:app`). |
| `rest/` | Entrada REST. |
| `agent/` | Cliente MCP y proveedor del modelo. |
| `mcp_server/` | Servidor MCP y herramientas. |
