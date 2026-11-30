# Pruebas unitarias y de adaptadores

Esta carpeta prueba validación, configuración, agente, herramientas y clientes del investigador.
Los puertos de red de los servidores auxiliares son reales; sus datos y el proveedor son dobles.
El catálogo completo de archivos está en ../README.md.

test_grpc_investigations.py construye AnalysisInvestigationGateway con gateway(backends),
comprueba fechas persistidas estables, rechazo de fechas ausentes, idempotencia de creación y
reintento completado, permisos e intentos agotados. REPORT es una salida sintética validada;
ME es identidad de prueba. No contacta al proveedor externo.

test_demo_investigation.py verifica que el demo acote la espera, cierre el servidor local y emita
un resumen sin texto generado. Ejecuta el flujo local de main con PolicyProvider y backend
simulado; no llama al proveedor real.

`test_provider_check.py` prueba `scripts.check_provider.main()`: solo requiere
credenciales del proveedor; rechaza configuración inválida y no imprime detalles
sensibles ante errores inesperados. Sus proveedores son dobles locales.

`test_gemini_provider.py` verifica `GeminiProvider` con operaciones del SDK
simuladas, incluyendo límites y fallos. `test_provider_factory.py` comprueba la
selección exclusiva, sin respaldo automático. `test_gemini_messages.py` usa tipos
reales del SDK para comprobar firmas, historial y correlación de llamadas. No
contactan al proveedor real. La prueba del contrato HTTP está en
`../integration/test_gemini_wire.py`, con transporte simulado.
