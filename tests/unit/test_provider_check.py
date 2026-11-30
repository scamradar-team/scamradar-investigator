"""Comprobación manual con configuración mínima y fallos sin datos sensibles."""
from types import SimpleNamespace

import pytest

from scripts import check_provider


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.mark.anyio
async def test_check_needs_only_provider_credentials(monkeypatch, capsys):
    monkeypatch.setenv("GEMINI_API_KEY", "credencial-sintetica-del-test")
    monkeypatch.setenv("GEMINI_MODEL", "modelo-de-prueba")
    monkeypatch.delenv("MCP_INTERNAL_TOKEN", raising=False)
    monkeypatch.delenv("BFF_INTERNAL_TOKEN", raising=False)

    class Provider:
        def __init__(self, settings):
            self.model = settings.gemini_model

        async def check(self):
            return SimpleNamespace(state="ready", model=self.model, detail="Configurado.", ready=True)

    monkeypatch.setattr(check_provider, "build_provider", Provider)
    assert await check_provider.main() == 0
    output = capsys.readouterr().out
    assert "ready" in output
    assert "credencial-sintetica" not in output


@pytest.mark.anyio
async def test_invalid_configuration_does_not_print_secrets(monkeypatch, capsys):
    monkeypatch.setenv("GEMINI_API_KEY", "credencial-sintetica-del-test")
    monkeypatch.setenv("PROVIDER_TIMEOUT_SECONDS", "0")
    assert await check_provider.main() == 1
    assert "credencial-sintetica" not in capsys.readouterr().out


@pytest.mark.anyio
async def test_unexpected_failure_is_sanitized(monkeypatch, capsys):
    class Provider:
        def __init__(self, *args):
            pass

        async def check(self):
            raise RuntimeError("detalle-privado-de-conexion")

    monkeypatch.setattr(check_provider, "build_provider", Provider)
    assert await check_provider.main() == 1
    assert "detalle-privado" not in capsys.readouterr().out
