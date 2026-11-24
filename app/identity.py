"""Identidad del usuario que origina una investigación (IdentityContextV1 del BFF).

La arma el BFF desde el JWT verificado (scamradar-bff/docs/authorization.md) y el investigador la
propaga sin modificar: en la sesión MCP (cabecera `x-scamradar-identity`) y en las llamadas gRPC a
analysis (metadato `x-scamradar-identity`). Nunca proviene del modelo ni del cliente web.
"""

import json
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from pydantic.alias_generators import to_camel

IDENTITY_HEADER = "x-scamradar-identity"
_MAX_ENCODED = 1024


class IdentityContext(BaseModel):
    """Contexto de identidad v1. analysis exige además que `subjectId` y `correlationId` sean UUID."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, extra="forbid", frozen=True)

    subject_id: str = Field(min_length=1, max_length=128)
    role: Literal["USER", "ADMIN"]
    correlation_id: str = Field(min_length=1, max_length=128)
    auth_version: Literal[1]


class InvalidIdentityError(ValueError):
    """La identidad recibida no cumple el formato v1."""


def encode_identity(identity: IdentityContext) -> str:
    """Serializa la identidad como JSON compacto con las claves en camelCase."""
    return json.dumps(identity.model_dump(by_alias=True), separators=(",", ":"))


def decode_identity(value: str | None) -> IdentityContext:
    """Lee una identidad serializada con `encode_identity`.

    Raises:
        InvalidIdentityError: si falta, es demasiado larga o no cumple el formato.
    """
    if not value or len(value) > _MAX_ENCODED:
        raise InvalidIdentityError("Identidad ausente o demasiado larga.")
    try:
        return IdentityContext.model_validate_json(value)
    except ValidationError as exc:
        raise InvalidIdentityError("Identidad con formato inválido.") from exc
