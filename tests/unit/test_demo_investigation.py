"""Pruebas locales del resumen y límites del demo sin llamar al proveedor."""

import asyncio
import json
from types import SimpleNamespace

import pytest

from scripts import demo_investigation
from tests.conftest import BFF_TOKEN, make_settings
from tests.doubles import InMemoryBackend
from tests.fake_provider import PolicyProvider


@pytest.fixture
def anyio_backend():
    return "asyncio"


def test_summary_exposes_only_synthetic_evidence_and_never_model_text(capsys):
    result = SimpleNamespace(
        status="COMPLETED", id="inv_1", case_id="case_01",
        report=SimpleNamespace(summary="texto privado del modelo", evidence=[SimpleNamespace(evidence_id="ev_code")]),
    )
    demo_investigation._print_summary(result, SimpleNamespace(model="modelo-prueba"))

    output = capsys.readouterr().out
    payload = json.loads(output)
    assert payload["estado"] == "COMPLETED"
    assert payload["modelo"] == "modelo-prueba"
    assert payload["evidencia"] == ["ev_code"]
    assert "texto privado" not in output


@pytest.mark.anyio
async def test_wait_for_result_is_bounded(monkeypatch):
    monkeypatch.setattr(demo_investigation, "INVESTIGATION_TIMEOUT_SECONDS", 0.01)
    backend = InMemoryBackend()
    backend.investigations["inv_1"] = SimpleNamespace(status="RUNNING")

    with pytest.raises(TimeoutError):
        await demo_investigation._wait_for_result(backend, "inv_1")


@pytest.mark.anyio
async def test_stop_server_sets_exit_and_waits_for_task():
    server = SimpleNamespace(should_exit=False)
    serving = asyncio.create_task(asyncio.sleep(0, result=True))

    await demo_investigation._stop_server(server, serving)

    assert server.should_exit is True
    assert serving.done()


@pytest.mark.anyio
async def test_stop_server_cancels_task_after_shutdown_deadline(monkeypatch):
    monkeypatch.setattr(demo_investigation, "SHUTDOWN_TIMEOUT_SECONDS", 0.01)
    server = SimpleNamespace(should_exit=False)
    serving = asyncio.create_task(asyncio.Event().wait())

    await demo_investigation._stop_server(server, serving)

    assert server.should_exit is True
    assert serving.cancelled()


@pytest.mark.anyio
async def test_main_runs_local_flow_and_prints_only_sanitized_summary(monkeypatch, capsys):
    provider = PolicyProvider()
    monkeypatch.setattr(demo_investigation, "_load_settings", lambda: make_settings(gemini_api_key="secreto-de-prueba", gemini_model="modelo-simulado"))
    monkeypatch.setattr(demo_investigation, "build_provider", lambda settings: provider)
    monkeypatch.setattr(demo_investigation, "TOTAL_TIMEOUT_SECONDS", 5)
    monkeypatch.setattr(demo_investigation, "START_TIMEOUT_SECONDS", 2)
    monkeypatch.setattr(demo_investigation, "INVESTIGATION_TIMEOUT_SECONDS", 4)

    exit_code = await demo_investigation.main()

    output = capsys.readouterr().out
    payload = json.loads(output)
    assert exit_code == 0
    assert payload["estado"] == "COMPLETED"
    assert payload["investigacion"] == "inv_1"
    assert payload["caso"] == "case_01"
    assert payload["evidencia"] == ["ev_code", "rep_ok"]
    assert payload["datos"] == "simulados en memoria; evidencia sintética"
    assert "secreto-de-prueba" not in output
    assert "Hay señales de riesgo" not in output
    assert "Reporte validado" not in output


@pytest.mark.anyio
async def test_main_sanitizes_configuration_errors(monkeypatch, capsys):
    def broken_settings():
        raise ValueError("fallo con secreto-que-no-debe-salir")

    monkeypatch.setattr(demo_investigation, "_load_settings", broken_settings)

    exit_code = await demo_investigation.main()

    output = capsys.readouterr().out
    assert exit_code == 1
    assert "prueba controlada no pudo completarse" in output
    assert "secreto-que-no-debe-salir" not in output
