# Automatización de investigator

`ci.yml` se ejecuta en cada push y pull request hacia `main`. El job tiene permisos
solo de lectura y un plazo de veinte minutos. No usa secretos del repositorio ni
llama al proveedor real del modelo.

Pasos:

1. **Dependencias**: instala Python 3.13 y `requirements-dev.txt` (con caché de pip).
2. **Pruebas**: ejecuta `python -m pytest --cov`. Incluye pruebas unitarias e integración
   con uvicorn, cliente MCP real sobre Streamable HTTP y servidores gRPC de prueba
   (`tests/grpc_fakes/`). El proveedor del modelo es simulado (`tests/fake_provider.py`).
   El umbral global del 60 % se define en `pyproject.toml` (`fail_under`); solo el código
   generado desde `protos/` queda fuera de la medición; la entrada ASGI se incluye.
3. **Imagen de producción**: construye `Dockerfile`.
4. **Arranque**: inicia el contenedor con tokens internos temporales (enmascarados en el
   registro) y espera respuesta 200 en `/health`. Si falla, muestra los registros.
5. **Limpieza**: elimina el contenedor aunque haya errores.

El pipeline no publica imágenes ni despliega; el despliegue integrado se coordina en
`scamradar-bff/deploy`. La comprobación con el proveedor real se hace aparte con
`scripts/check_provider.py`.

Ejecución local equivalente:

```bash
python -m pip install -r requirements-dev.txt
python -m pytest --cov --cov-report=term-missing
docker build -t scamradar-investigator:ci .
```

También se puede ejecutar la suite sin instalar dependencias en el host con
`Dockerfile.test`; comandos y evidencia en `tests/quality-verification.md`.
