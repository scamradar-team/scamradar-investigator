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
