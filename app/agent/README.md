# app/agent

Agente investigador. No es un chatbot: recibe un caso, consulta herramientas MCP y entrega un informe.

## mcp_client.py
- `McpToolClient(url, token, identity, timeout_seconds)`: contexto asíncrono que abre una sesión
  MCP real (Streamable HTTP) con el token interno y la identidad del usuario (`x-scamradar-identity`).
  - `list_tools()`, `list_tool_names()`, `call_tool(name, arguments)` (lanza `McpToolError` si falla).

## provider_types.py
- `ProviderStatus`, `ToolCall`, `ModelTurn` (texto, herramientas pedidas y bloques para el historial).
- `LlmProvider` (Protocol): `model`, `check()` y `complete(system, messages, tools, max_tokens)`.
- `ProviderNotConfiguredError`, `ProviderUnavailableError`.

## provider.py
- `AnthropicProvider(api_key, model, timeout_seconds)`: SDK oficial; modelo configurable con `ANTHROPIC_MODEL`.
  - `check()`: consulta el modelo sin generar texto.
  - `complete(...)`: una llamada a la API de mensajes con herramientas; convierte errores del SDK en
    `ProviderUnavailableError` sin incluir datos sensibles.

## prompts.py
- `SYSTEM_PROMPT`: procedimiento y reglas (datos no confiables, no inventar, reportes pendientes no
  verificados, sin afirmar fraude ni seguridad). `build_task(case_id)`: mensaje inicial.

## report.py
- `SUBMIT_TOOL`: herramienta local `submit_report` con el esquema del informe.
- `collect_ids(data)`: identificadores citables devueltos por las herramientas.
- `validate_report(arguments, known_ids)`: valida formato y que cada `evidenceId` provenga de una
  herramienta; si no, lanza `ReportRejectedError` y el mensaje vuelve al modelo para que corrija.

## loop.py
- `run_agent(provider, session, case_id, limits)` → `InvestigationReport`.
  - El modelo decide qué consultar entre `READ_TOOLS` (`get_case`, `get_analysis_evidence`,
    `find_domain_reports`); no puede guardar informes ni usar otras herramientas.
  - `case_id` lo fija la investigación aunque el modelo envíe otro.
  - Los resultados se recortan a `max_result_chars` y se marcan como datos no confiables.
  - Exige leer el caso antes de entregar. Si `get_case` falla → `AgentFailure(TOOL_UNAVAILABLE)`;
    si otra herramienta falla, el error se informa al modelo y la investigación continúa.
  - Sin informe válido tras `max_steps` → `AgentFailure`.
- `AgentLimits(max_steps, max_result_chars, max_output_tokens)`, `ToolSession` (Protocol).

## Proveedor Gemini y selección

- `provider_factory.py`: `build_provider(settings)` devuelve el proveedor indicado
  por `LLM_PROVIDER`: Gemini por defecto, Anthropic solo si se selecciona. No hay
  cambios automáticos de proveedor ni uso de una clave alternativa ante un fallo.
- `gemini_provider.py`: `GeminiProvider(api_key, model, timeout_seconds)` usa el SDK
  oficial `google-genai`. `check()` consulta metadatos sin generar; `complete(system,
  messages, tools, max_tokens)` convierte el historial y devuelve `ModelTurn`.
  Define herramientas de función sin búsqueda web, lectura de URL ni ejecución
  automática del SDK. El agente conserva la ejecución MCP autorizada. Configura un
  intento por petición, timeout y límite de salida. `aclose()` retira conexiones.
- `gemini_messages.py`: `to_contents(messages)` devuelve `Content` del SDK y enlaza
  los resultados con la llamada correspondiente. `to_turn(response)` convierte
  las partes devueltas a texto y `ToolCall`, conservando firmas y partes originales
  para el siguiente paso. Los pensamientos no se exponen como texto del informe;
  respuestas vacías/resultados huérfanos producen `ProviderUnavailableError` saneado.

El modelo inicial es `gemini-3.5-flash-lite`, configurable mediante `GEMINI_MODEL`;
la clave se suministra en `GEMINI_API_KEY`. El nivel gratuito depende de la cuota
activa de la cuenta: la aplicación no promete disponibilidad ilimitada. Errores
SDK o cuota agotada mantienen el estado fallido, sin inventar informes ni reintentar
con otra cuenta. Referencias: SDK oficial https://googleapis.github.io/python-genai/
y capacidades https://ai.google.dev/gemini-api/docs/models/gemini-3.5-flash-lite.
