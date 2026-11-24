# protos

Copias de los contratos gRPC que consume el investigador. **No se editan aquí**: el dueño de cada
contrato es su servicio.

| Archivo | Origen | Servicio |
| --- | --- | --- |
| `cases.proto` | `scamradar-analysis/protos/cases.proto` | `scamradar.cases.v1.Cases` |
| `reports.proto` | `scamradar-reports/ScamRadar.Reports.Api/Protos/reports.proto` | `reports.Reports` |

Si el contrato cambia en su repositorio, se copia de nuevo y se regeneran los stubs:

```bash
python -m scripts.generate_protos
```

El código generado queda en `app/grpc_clients/generated/` y se versiona (no requiere
`grpcio-tools` para ejecutar el servicio).
