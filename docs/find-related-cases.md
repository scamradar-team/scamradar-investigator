# Propuesta de contrato: `find_related_cases`

Estado: **pendiente de aprobación** por el responsable de scamradar-analysis. No hay implementación
ni simulación en el investigador hasta que analysis exponga la operación.

## Motivo

La herramienta MCP `find_related_cases` debe encontrar coincidencias normalizadas con otros casos,
solo con permisos y datos mínimos. Hoy el servicio `scamradar.cases.v1.Cases` no tiene ninguna
operación de búsqueda: solo `GetCase`, `GetAnalysis` y las de trabajos. El investigador no consulta
tablas ajenas ni puede inventar esa información, así que la herramienta no se registra todavía.

## Operación propuesta en analysis

```proto
message RelatedCasesRequest {
  string case_id = 1;      // caso de la investigación, propiedad del usuario de x-scamradar-identity
  int32 limit = 2;         // 1 a 20; por defecto 10
}

message RelatedCase {
  string case_id = 1;
  string created_at = 2;   // ISO 8601 UTC
  repeated string matches = 3;  // DOMAIN | DECLARED_SELLER
  bool analyzed = 4;
  int32 score = 5;         // solo si analyzed
}

message RelatedCasesReply { repeated RelatedCase cases = 1; }

rpc FindRelatedCases(RelatedCasesRequest) returns (RelatedCasesReply);
```

Reglas sugeridas:

- Solo devuelve casos del **mismo usuario** (`subjectId` de la identidad); nunca casos ajenos, ni
  siquiera su existencia o cantidad.
- Coincidencia por dominio normalizado del enlace y por vendedor declarado normalizado (minúsculas,
  espacios colapsados). Un vendedor declarado no prueba identidad: es solo una coincidencia de texto.
- Excluye el propio `case_id`. Sin texto de la oferta ni URL en la respuesta: el agente puede pedir
  el detalle de un caso propio con `get_case` si lo necesita.
- `NOT_FOUND` si el caso no existe o es ajeno (mismo criterio que `GetCase`).

## Lado del investigador (cuando exista)

- Cliente en `app/grpc_clients/analysis_cases.py` y puerto `CaseGateway.find_related_cases`.
- Herramienta `find_related_cases()` acotada al caso de la investigación (el agente fija `case_id`,
  como en `get_case`) y agregada a `READ_TOOLS`.
- Pruebas: sin coincidencias, coincidencia por dominio y por vendedor, caso ajeno y servicio caído.
