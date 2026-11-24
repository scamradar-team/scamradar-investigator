"""Conexión gRPC compartida: canal perezoso, metadatos de autenticación y clasificación de errores."""

import logging
from collections.abc import Sequence

import grpc

from app.identity import IDENTITY_HEADER, IdentityContext, encode_identity

logger = logging.getLogger("scamradar.investigator.grpc")

INTERNAL_TOKEN_HEADER = "x-internal-token"

# Códigos que indican que el recurso no existe o no es del usuario (no se distingue).
NOT_FOUND_CODES = frozenset({grpc.StatusCode.NOT_FOUND, grpc.StatusCode.PERMISSION_DENIED})
# Códigos que indican conflicto de estado o de idempotencia.
CONFLICT_CODES = frozenset({grpc.StatusCode.ALREADY_EXISTS, grpc.StatusCode.FAILED_PRECONDITION, grpc.StatusCode.ABORTED})


class GrpcConnection:
    """Canal gRPC asíncrono hacia un servicio.

    El canal se crea en el primer uso para que pertenezca al bucle de eventos que lo utiliza
    (uvicorn arranca su propio bucle después de construir la aplicación).
    """

    def __init__(self, target: str, timeout_seconds: float, internal_token: str | None = None) -> None:
        self.target = target
        self.timeout = timeout_seconds
        self._token = internal_token
        self._channel: grpc.aio.Channel | None = None

    @property
    def channel(self) -> grpc.aio.Channel:
        if self._channel is None:
            # TODO de seguridad: usar TLS (grpc.aio.secure_channel) cuando el equipo acuerde certificados.
            self._channel = grpc.aio.insecure_channel(self.target)
        return self._channel

    def metadata(self, identity: IdentityContext | None = None) -> Sequence[tuple[str, str]]:
        """Metadatos de cada llamada: token interno y, si corresponde, la identidad del usuario."""
        values: list[tuple[str, str]] = []
        if self._token:
            values.append((INTERNAL_TOKEN_HEADER, self._token))
        if identity is not None:
            values.append((IDENTITY_HEADER, encode_identity(identity)))
        return values

    async def close(self) -> None:
        if self._channel is not None:
            await self._channel.close()
            self._channel = None


def status_of(error: grpc.aio.AioRpcError) -> grpc.StatusCode:
    """Código de estado de un error gRPC."""
    return error.code()


def describe(service: str, error: grpc.aio.AioRpcError) -> str:
    """Mensaje seguro para registros y para el agente: servicio y código, sin detalles internos."""
    code = status_of(error)
    if code == grpc.StatusCode.UNAUTHENTICATED:
        logger.warning("%s rechazó la credencial interna o la identidad (revisa los tokens).", service)
        return f"{service} rechazó la autenticación interna."
    if code in {grpc.StatusCode.UNAVAILABLE, grpc.StatusCode.DEADLINE_EXCEEDED}:
        return f"{service} no está disponible en este momento."
    logger.warning("%s respondió %s", service, code.name)
    return f"{service} no pudo completar la consulta ({code.name})."
