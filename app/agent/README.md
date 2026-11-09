# app/agent

Componentes del agente. En SR-T006 solo existen las piezas base; el bucle del agente es de SR-T012.

## mcp_client.py
- `McpToolClient(url, token, actor_user_id, timeout_seconds)`: contexto asíncrono que abre una sesión
  MCP real (Streamable HTTP) con el token interno y la cabecera del usuario.
  - `list_tools()`: nombre, descripción y esquema de entrada de cada herramienta.
  - `list_tool_names()`.
  - `call_tool(name, arguments)`: devuelve el resultado estructurado; lanza `McpToolError` si falla.

## provider.py
- `ProviderStatus(state, model, detail)`: `ready`, `not_configured`, `invalid_credentials`,
  `model_unavailable` o `unreachable`. `detail` nunca contiene la clave.
- `LlmProvider` (Protocol): `model` y `check()`.
- `AnthropicProvider(api_key, model, timeout_seconds)`: SDK oficial; `check()` consulta el modelo sin
  generar texto. `require_client()` lanza `ProviderNotConfiguredError` si no hay clave.
- La cuota y el presupuesto se verifican en la consola del proveedor.
