# tests

Pruebas con `pytest` (plugin de `anyio` para código asíncrono). Ejecutar: `python -m pytest --cov`.

| Archivo | Qué prueba |
| --- | --- |
| `conftest.py` | `make_settings()`, tokens de prueba y el fixture `live_server` (`LiveServer`: URL, dobles y proveedor), que levanta la app con **uvicorn real** en un puerto libre. |
| `doubles.py` | `InMemoryBackend`: dobles en memoria de casos, análisis, reportes e investigaciones. `OWNER`, `OTHER` (UUID) e `identity_for(subject)`. |
| `grpc_fakes/` | Servidores **gRPC reales** de prueba: `FakeCases` (reglas de analysis: token, identidad con UUID, caso propio, idempotencia, intentos y estados de trabajos) y `FakeReports`; `start_server`. Fixture `grpc_backends` en `conftest.py`. |
| `unit/test_grpc_clients.py` | Clientes de casos, análisis y reportes: mapeo, propiedad, token o identidad inválidos, servicio caído. |
| `unit/test_grpc_investigations.py` | Trabajos en analysis: `case_id`, idempotencia, caso ajeno, ciclo completo, código de fallo, reintento e intentos agotados. |
| `unit/test_grpc_config.py` | Variables gRPC, construcción de accesos, metadatos e identidad. |
| `fake_provider.py` | `ScriptedProvider` (guion fijo de pasos), `PolicyProvider` (modelo simulado determinista) y `turn(...)`. |
| `unit/test_agent_loop.py` | Secuencia de herramientas, caso fijado por la investigación, rechazo de evidencias inventadas, herramientas no permitidas, fallos y límites. |
| `unit/test_runner.py` | Guardado mediante la herramienta MCP y cada código de fallo (proveedor, herramienta, tiempo, error interno). |
| `unit/test_report.py` | Validación del informe e identificadores citables. |
| `unit/test_rest_investigations.py` | Token del BFF, 202, idempotencia, errores 400/404/409/503 y reintento. |
| `unit/test_get_case_tool.py` | Esquemas tipados de las herramientas y gateways sin configurar. |
| `unit/test_related_cases.py` | `find_related_cases`: normalización, orden y límite; paginación de `ListCases` solo con casos propios; caso ajeno, servicio caído y herramienta por HTTP. |
| `unit/test_report_details.py` | `get_report_details`: proyección mínima, texto recortado, estados, dominio ajeno o id inválido, servicio caído y esquema marcado como no confiable. |
| `unit/test_prompt_injection.py` | Instrucciones maliciosas en oferta y reporte: un modelo que las obedece no puede guardar, validar, abrir URLs, cambiar el caso ni citar ids inventados. |
| `unit/test_provider_check.py` | Entrada manual de salud: solo clave/modelo, configuración inválida y fallos saneados; proveedor simulado, sin API externa. |
| `unit/test_demo_investigation.py` | Plazos, cierre, errores de configuración y recorrido REST/MCP local con proveedor/backend simulados; resumen sin texto generado. |
| `unit/test_gemini_provider.py`, `unit/test_provider_factory.py` | SDK Gemini simulado: selección exclusiva, metadatos, límites, fallos saneados y cierre de conexiones. |
| `unit/test_gemini_messages.py` | Tipos reales del SDK: firmas, llamadas, resultados correlacionados y contenido vacío/huérfano. |
| `integration/test_gemini_wire.py` | Serialización HTTP del SDK real con transporte simulado; claves sintéticas, sin API externa. |
| `unit/test_provider.py` | Proveedor Anthropic con cliente simulado: estados, conversión de bloques y errores sin filtrar la clave. |
| `unit/test_config_and_auth.py`, `unit/test_health.py` | Configuración, token interno de MCP y salud. |
| `integration/test_mcp_http.py` | Descubrimiento e invocación por **Streamable HTTP real**, autorización por usuario y 401 sin token. |
| `integration/test_grpc_flow.py` | App configurada solo por variables (como en producción): REST → agente → MCP → gRPC → informe guardado en analysis; caso ajeno rechazado sin crear trabajo; fallo del proveedor guardado y reintento que completa el mismo trabajo. |
| `integration/test_investigation_flow.py` | Recorrido completo con servidor real: REST 202 → agente → MCP → informe persistido; fallo del proveedor y reintento; un trabajo activo por caso. |

Los dobles y servidores de prueba no reemplazan una prueba contra analysis, reports y el proveedor reales. Para el proveedor
existen las comprobaciones manuales de `scripts/`.

Resultados y reproducción Docker, con separación de proveedor simulado y prueba
externa: [quality-verification.md](quality-verification.md).
