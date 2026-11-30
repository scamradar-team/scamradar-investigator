# app

Código del servicio.

| Archivo / carpeta | Contenido |
| --- | --- |
| `config.py` | `Settings` (pydantic-settings): variables de entorno; secretos como `SecretStr`; vacío equivale a no configurado. `LLM_PROVIDER` elige Gemini/Anthropic; Gemini es el valor inicial. `get_settings()` las lee una vez. |
| `identity.py` | `IdentityContext` (identidad v1 del BFF), `encode_identity`, `decode_identity`, `IDENTITY_HEADER`. |
| `main.py` | `create_app(settings?, gateways?, provider?)`: arma FastAPI, el ejecutor de investigaciones y el servidor MCP en `/mcp` detrás del token interno. Los parámetros permiten inyectar dobles en pruebas. |
| `asgi.py` | `app` para uvicorn (`uvicorn app.asgi:app`). |
| `rest/` | Entrada REST. |
| `investigations/` | Trabajos de investigación: modelos, persistencia vía analysis y ejecución. |
| `agent/` | Cliente MCP, proveedor del modelo y bucle del agente. |
| `mcp_server/` | Servidor MCP y herramientas. |
| `grpc_clients/` | Clientes gRPC de analysis y reports, y código generado. |
