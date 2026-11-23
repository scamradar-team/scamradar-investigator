"""Ejecutor de investigaciones: estados, guardado mediante MCP y fallos controlados."""

import asyncio
from contextlib import asynccontextmanager
from typing import Any

import pytest

from app.agent.loop import AgentLimits
from app.agent.mcp_client import McpToolError
from app.agent.provider_types import ProviderNotConfiguredError, ProviderUnavailableError
from app.investigations.models import FailureCode, InvestigationReport, InvestigationStatus
from app.investigations.runner import InvestigationRunner
from tests.doubles import OWNER, InMemoryBackend, identity_for
from tests.fake_provider import ScriptedProvider, turn
from tests.unit.test_agent_loop import REPORT, FakeSession, session

pytestmark = pytest.mark.anyio

HAPPY = [("get_case", {}), ("get_analysis_evidence", {})]


def script(*extra: Any) -> list[Any]:
    return [turn(HAPPY[0]), turn(HAPPY[1]), turn(("submit_report", REPORT)), *extra]


async def setup(provider: ScriptedProvider, tools: FakeSession | Exception, timeout: float = 5.0):
    backend = InMemoryBackend()
    investigation, _ = await backend.create("case_01", identity_for(), "k1")

    @asynccontextmanager
    async def factory(identity):
        assert identity.subject_id == OWNER
        if isinstance(tools, Exception):
            raise tools
        yield tools

    runner = InvestigationRunner(backend, provider, factory, AgentLimits(), timeout)
    return backend, runner, investigation


async def test_completes_and_saves_report_through_mcp_tool() -> None:
    tools = session()

    async def save(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        if name == "save_investigation_report":
            await backend.complete(arguments["investigation_id"], identity_for(), InvestigationReport.model_validate(arguments["report"]))
            return {"saved": True}
        return await FakeSession.call_tool(tools, name, arguments)

    tools.call_tool = save  # type: ignore[method-assign]
    backend, runner, investigation = await setup(ScriptedProvider(script()), tools)
    runner.schedule(investigation, identity_for())
    await runner.wait_idle()
    saved = backend.investigations[investigation.id]
    assert saved.status == InvestigationStatus.COMPLETED
    assert saved.report and saved.report.evidence[0].evidence_id == "ev_1"


@pytest.mark.parametrize(
    ("provider_script", "tools", "expected"),
    [
        ([ProviderUnavailableError("x")], session(), FailureCode.PROVIDER_UNAVAILABLE),
        ([ProviderNotConfiguredError("x")], session(), FailureCode.PROVIDER_UNAVAILABLE),
        ([turn(("get_case", {}))], session(get_case=McpToolError("caído")), FailureCode.TOOL_UNAVAILABLE),
        (script(), session(save_investigation_report=McpToolError("sin persistencia")), FailureCode.TOOL_UNAVAILABLE),
        (script(), ConnectionError("MCP inalcanzable"), FailureCode.TOOL_UNAVAILABLE),
        (script(), session(get_analysis_evidence=RuntimeError("bug")), FailureCode.INTERNAL_ERROR),
    ],
)
async def test_records_failure_code_without_inventing_report(provider_script: list[Any], tools: Any, expected: FailureCode) -> None:
    backend, runner, investigation = await setup(ScriptedProvider(provider_script), tools)
    runner.schedule(investigation, identity_for())
    await runner.wait_idle()
    saved = backend.investigations[investigation.id]
    assert (saved.status, saved.failure_code, saved.report) == (InvestigationStatus.FAILED, expected, None)


async def test_time_limit() -> None:
    provider = ScriptedProvider([])

    async def slow(*_: Any, **__: Any) -> None:
        await asyncio.sleep(5)

    provider.complete = slow  # type: ignore[method-assign, assignment]
    backend, runner, investigation = await setup(provider, session(), timeout=0.1)
    assert await runner.run(investigation, identity_for()) == FailureCode.TIME_LIMIT_EXCEEDED


async def test_failure_to_record_failure_does_not_crash() -> None:
    backend, runner, investigation = await setup(ScriptedProvider([ProviderUnavailableError("x")]), session())

    async def broken(*_: Any) -> None:
        raise RuntimeError("analysis caído")

    backend.fail = broken  # type: ignore[method-assign]
    runner.schedule(investigation, identity_for())
    await runner.wait_idle()
    assert backend.investigations[investigation.id].status == InvestigationStatus.RUNNING


async def test_job_already_claimed_is_skipped_without_marking_failure() -> None:
    backend, runner, investigation = await setup(ScriptedProvider(script()), session())
    await backend.mark_running(investigation.id, identity_for())  # otra ejecución ya lo tomó
    provider_calls = runner._provider.requests  # type: ignore[attr-defined]
    runner.schedule(investigation, identity_for())
    await runner.wait_idle()
    assert backend.investigations[investigation.id].status == InvestigationStatus.RUNNING
    assert provider_calls == []


async def test_analysis_down_when_claiming_leaves_job_pending() -> None:
    backend, runner, investigation = await setup(ScriptedProvider(script()), session())

    async def down(*_: Any) -> None:
        raise ConnectionError("analysis caído")

    backend.mark_running = down  # type: ignore[method-assign]
    runner.schedule(investigation, identity_for())
    await runner.wait_idle()
    assert backend.investigations[investigation.id].status == InvestigationStatus.PENDING
