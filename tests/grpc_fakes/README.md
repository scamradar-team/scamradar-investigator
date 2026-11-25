# Servidores de prueba

- __init__.py: start_server(cases, reports) levanta gRPC local con ambos dobles.
- cases.py: FakeCases valida token/identidad/propiedad y conserva casos, análisis y trabajos
  en memoria; usa jobs.py para reintentos y serialización. No demuestra persistencia real.
- jobs.py: now() produce fechas del doble; job_message(job) serializa el trabajo sin cambiar
  sus fechas; retry_job(server, request, context) conserva claves y simula el límite de activos.
- reports.py: FakeReports conserva antecedentes de prueba utilizados por el cliente gRPC.
