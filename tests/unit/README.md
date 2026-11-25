# Pruebas unitarias y de adaptadores

Esta carpeta prueba validación, configuración, agente, herramientas y clientes del investigador.
Los puertos de red de los servidores auxiliares son reales; sus datos y el proveedor son dobles.
El catálogo completo de archivos está en ../README.md.

test_grpc_investigations.py construye AnalysisInvestigationGateway con gateway(backends),
comprueba fechas persistidas estables, rechazo de fechas ausentes, idempotencia de creación y
reintento completado, permisos e intentos agotados. REPORT es una salida sintética validada;
ME es identidad de prueba. No contacta al proveedor externo.
