"""Ejecución en segundo plano de investigaciones: estados, límite de tiempo y registro de fallos."""

import asyncio
import logging
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager

from app.agent.loop import AgentFailure, AgentLimits, ToolSession, run_agent
from app.agent.mcp_client import McpToolError
from app.agent.provider_types import LlmProvider, ProviderNotConfiguredError, ProviderUnavailableError
from app.identity import IdentityContext
from app.investigations.gateway import InvestigationConflictError, InvestigationGateway
from app.investigations.models import FailureCode, Investigation
from app.mcp_server.tools.save_investigation_report import TOOL_NAME as SAVE_TOOL

logger = logging.getLogger("scamradar.investigator")

# Crea la sesión MCP de una investigación con la identidad del usuario.
SessionFactory = Callable[[IdentityContext], AbstractAsyncContextManager[ToolSession]]


class InvestigationRunner:
    """Procesa investigaciones sin bloquear la solicitud REST.

    El informe se guarda llamando a la herramienta MCP `save_investigation_report` (el modelo no la
    ve). Los fallos se registran con un código; nunca se inventa un resultado.
    """

    def __init__(
        self,
        gateway: InvestigationGateway,
        provider: LlmProvider,
        session_factory: SessionFactory,
        limits: AgentLimits,
        timeout_seconds: float,
        max_concurrent: int = 2,
    ) -> None:
        self._gateway = gateway
        self._provider = provider
        self._session_factory = session_factory
        self._limits = limits
        self._timeout = timeout_seconds
        self._slots = asyncio.Semaphore(max_concurrent)
        self._tasks: set[asyncio.Task[None]] = set()

    def schedule(self, investigation: Investigation, identity: IdentityContext) -> None:
        """Encola la investigación; devuelve de inmediato."""
        task = asyncio.create_task(self._guarded(investigation, identity))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def wait_idle(self) -> None:
        """Espera a que terminen las investigaciones en curso (apagado ordenado y pruebas)."""
        while self._tasks:
            await asyncio.gather(*list(self._tasks), return_exceptions=True)

    async def _guarded(self, investigation: Investigation, identity: IdentityContext) -> None:
        async with self._slots:
            try:
                await self._gateway.mark_running(investigation.id, identity)
            except InvestigationConflictError:
                logger.info("La investigación %s ya fue tomada por otro proceso.", investigation.id)
                return
            except Exception:  # noqa: BLE001 - el trabajo sigue PENDING y puede reintentarse
                logger.exception("No se pudo marcar en ejecución la investigación %s", investigation.id)
                return
            failure = await self.run(investigation, identity)
        if failure is None:
            return
        try:
            await self._gateway.fail(investigation.id, identity, failure)
        except Exception:  # noqa: BLE001 - no hay a quién propagarlo; queda en el registro
            logger.exception("No se pudo registrar el fallo de la investigación %s", investigation.id)

    async def run(self, investigation: Investigation, identity: IdentityContext) -> FailureCode | None:
        """Ejecuta una investigación ya marcada RUNNING. Devuelve None si se completó, o el código de fallo."""
        connected = False
        try:
            async with asyncio.timeout(self._timeout):
                async with self._session_factory(identity) as session:
                    connected = True
                    report = await run_agent(self._provider, session, investigation.case_id, self._limits)
                    payload = {"investigation_id": investigation.id, "report": report.model_dump(by_alias=True)}
                    await session.call_tool(SAVE_TOOL, payload)
            return None
        except TimeoutError:
            code = FailureCode.TIME_LIMIT_EXCEEDED
        except (ProviderNotConfiguredError, ProviderUnavailableError):
            code = FailureCode.PROVIDER_UNAVAILABLE
        except AgentFailure as exc:
            code = exc.code
        except McpToolError:
            code = FailureCode.TOOL_UNAVAILABLE
        except Exception:  # noqa: BLE001 - se clasifica y registra sin detalles en la respuesta
            code = FailureCode.INTERNAL_ERROR if connected else FailureCode.TOOL_UNAVAILABLE
            logger.exception("Fallo inesperado en la investigación %s", investigation.id)
        logger.warning("Investigación %s fallida: %s", investigation.id, code.value)
        return code
