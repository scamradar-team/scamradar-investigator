"""Conversión entre el historial interno del agente y los tipos de Gemini."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any
from uuid import uuid4

from app.agent.provider_types import ModelTurn, ProviderUnavailableError, ToolCall

if TYPE_CHECKING:
    from google.genai import types


def _text(value: Any) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return "\n".join(str(item.get("text", "")) for item in value if isinstance(item, dict) and item.get("type") == "text")
    return str(value)


def to_contents(messages: list[dict[str, Any]]) -> list[types.Content]:
    """Convierte historial de mensajes en Content, conservando los Parts originales."""
    from google.genai import types

    contents: list[types.Content] = []
    calls: dict[str, tuple[str, str | None]] = {}
    for message in messages:
        role = "model" if message.get("role") == "assistant" else "user"
        parts: list[types.Part] = []
        message_content = message.get("content", [])
        if isinstance(message_content, str):
            message_content = [{"type": "text", "text": message_content}]
        for block in message_content:
            if not isinstance(block, dict):
                parts.append(types.Part(text=str(block)))
                continue
            if "gemini_part" in block:
                parts.append(types.Part(**block["gemini_part"]))
                if block.get("type") == "tool_use":
                    raw_call = block["gemini_part"].get("function_call") or {}
                    calls[str(block.get("id", ""))] = (str(block.get("name", "")), raw_call.get("id"))
                continue
            kind = block.get("type")
            if kind == "text":
                parts.append(types.Part(text=str(block.get("text", ""))))
            elif kind == "tool_use":
                call_id = str(block.get("id") or uuid4())
                calls[call_id] = (str(block["name"]), None)
                parts.append(types.Part(function_call=types.FunctionCall(name=block["name"], args=block.get("input", {}))))
            elif kind == "tool_result":
                call_id = str(block.get("tool_use_id", ""))
                if call_id not in calls:
                    raise ProviderUnavailableError("El historial de herramientas no es válido.")
                name, provider_id = calls[call_id]
                payload = {"error" if block.get("is_error") else "result": _text(block.get("content", ""))}
                response: dict[str, Any] = {"name": name, "response": payload}
                if provider_id is not None:
                    response["id"] = provider_id
                parts.append(types.Part(function_response=types.FunctionResponse(**response)))
        if parts:
            contents.append(types.Content(role=role, parts=parts))
    return contents


def to_turn(response: types.GenerateContentResponse) -> ModelTurn:
    """Extrae texto y llamadas solicitadas, guardando cada Part original para el turno siguiente."""
    try:
        candidates = response.candidates
        if not candidates or not candidates[0].content or not candidates[0].content.parts:
            raise ValueError
        parts = candidates[0].content.parts
        content: list[dict[str, Any]] = []
        calls: list[ToolCall] = []
        texts: list[str] = []
        for part in parts:
            raw = part.model_dump(mode="python", exclude_none=True)
            function = getattr(part, "function_call", None)
            if function is not None:
                call_id = getattr(function, "id", None) or str(uuid4())
                arguments = dict(getattr(function, "args", None) or {})
                name = str(function.name)
                calls.append(ToolCall(id=call_id, name=name, arguments=arguments))
                content.append({"type": "tool_use", "id": call_id, "name": name, "input": arguments, "gemini_part": raw})
            elif getattr(part, "text", None) is not None and not getattr(part, "thought", False):
                text = str(part.text)
                texts.append(text)
                content.append({"type": "text", "text": text, "gemini_part": raw})
            else:
                content.append({"type": "gemini_part", "gemini_part": raw})
        if not texts and not calls:
            raise ValueError
        return ModelTurn(text="\n".join(texts), tool_calls=calls, content=content)
    except Exception:
        raise ProviderUnavailableError("El proveedor no entregó una respuesta válida.") from None
