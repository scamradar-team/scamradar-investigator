# `find_related_cases`

Herramienta MCP que busca **otros casos del mismo usuario** con el mismo dominio o el mismo vendedor
declarado que el caso investigado. Ayuda al agente a notar patrones (por ejemplo, varias ofertas del
mismo sitio) sin exponer datos de otras personas.

## Cómo funciona

1. El agente la llama; el `case_id` lo fija la investigación, igual que en `get_case`.
2. `AnalysisCasesClient.find_related_cases` lee el caso con `Cases.GetCase` (un caso ajeno o inexistente
   responde lo mismo: "no existe o no está autorizado").
3. Recorre `Cases.ListCases` con la identidad del usuario: analysis solo devuelve sus casos, del más
   reciente al más antiguo. Se revisan hasta 5 páginas de 100 (500 casos recientes).
4. `related_cases.find_related` compara dominio (minúsculas, sin punto final) y vendedor declarado
   (minúsculas, espacios colapsados), excluye el propio caso y entrega hasta 10 resultados.

## Qué devuelve

`{ case_id, related: [{ case_id, created_at, matches: ["DOMAIN" | "DECLARED_SELLER"] }] }`

Sin texto de la oferta, enlace ni vendedor: solo lo necesario para mencionar la coincidencia. Los
`case_id` relacionados se pueden citar como evidencia en el informe. Un vendedor declarado igual no
prueba identidad ni culpabilidad, y no tener coincidencias no prueba nada.

## Dependencia

Usa `ListCases`, agregado en scamradar-analysis (PR #10, historial privado de casos). El contrato se
copió a `protos/cases.proto` y los stubs se regeneraron con `python -m scripts.generate_protos`.
Casos de otros usuarios nunca forman parte de la comparación.
