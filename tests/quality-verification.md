# Verificación de calidad del investigador

Ejecución local del 30/11/2026 con Docker Linux arm64, desde la revisión base
`902feecc50071a485c3376d3aa97b5ee99d910e6` y los cambios de esta entrega.

## Pruebas automáticas

La imagen `Dockerfile.test` ejecutó **130 pruebas aprobadas** con la red externa
deshabilitada. La cobertura de líneas fue **95,18 %**, sobre el mínimo del 60 %.
Se incluyó la entrada ASGI en la medición; solo se excluye protobuf generado.
La imagen de producción también se construyó correctamente. El pipeline existente
de la revisión base estaba aprobado y conserva su proveedor simulado en CI.

Las suites cubren permisos de casos y reportes, seis herramientas MCP, salida
estructurada y referencias de evidencia, idempotencia de trabajos/informes,
proveedor caído, reintento y límites de pasos/tiempo/entrada. Las ofertas e informes
con instrucciones maliciosas no pueden abrir URLs, validar reportes, cambiar el
caso investigado ni guardar evidencias inventadas.

Las conexiones REST y MCP se prueban con servidores HTTP locales reales; las
pruebas gRPC usan servidores de prueba. Proveedor y datos de negocio de esas suites
son dobles explícitos. No se presentan como prueba de acceso externo al modelo.

## Comprobación manual controlada

`check_provider.py` comprueba acceso al modelo y limita la operación a 45 segundos.
Solo necesita clave/modelo; genera credenciales internas efímeras que no comparte.
`demo_investigation.py` usa proveedor real y un backend sintético en memoria, con
cliente MCP real por HTTP local. Limita inicio, petición, investigación y cierre;
libera el servidor ante errores. El resumen omite credenciales y texto generado.
Sus pruebas automáticas simulan también el proveedor y comprueban errores saneados.

Para reproducir ambas operaciones, usar los comandos Docker y el archivo privado
externo descritos en el README raíz. La prueba de generación consume tokens y
requiere acceso al modelo y saldo/cuota disponibles en la cuenta del proveedor.

## Comprobación con el proveedor real (30/11/2026)

Se ejecutaron ambas operaciones con `gemini-3.5-flash-lite` en el nivel gratuito
de la Gemini API, usando un archivo de entorno privado fuera del repositorio.

- `check_provider`: estado `ready` para el modelo configurado.
- `demo_investigation`: investigación `COMPLETED`. El agente hizo tres pasos de
  generación contra el proveedor real, consultó las herramientas por MCP sobre
  HTTP local y entregó un informe validado que cita las evidencias `ev_code` y
  `case_01`.

Los datos de negocio fueron sintéticos (`InMemoryBackend`); esta ejecución prueba
el proveedor, el bucle del agente y MCP reales, no los servicios analysis ni reports.
No se registraron la clave ni el texto generado.

## Contrato de la fuente de evidencias (30/11/2026)

Un recorrido GraphQL real con Gemini en el entorno integral mostró que el modelo podía usar el
nombre de la herramienta (`get_case`) como `source`, valor que el BFF rechaza. `source` quedó
limitado a `analysis` o `reports` en el modelo y en el esquema de `submit_report`; un valor
distinto vuelve al agente como informe rechazado para que lo corrija. Tras el cambio, 137 pruebas
aprobadas (95,19 %) y el recorrido GraphQL terminó en `COMPLETED` con el informe visible.
