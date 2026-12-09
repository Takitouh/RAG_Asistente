"""Transporte de texto estructurado para las APIs externas."""
from __future__ import annotations

import json
import re

import httpx
from pydantic import SecretStr

from normativa.generation.providers import (
    GenerationCompletion, GenerationError, GenerationRequest, GenerationTimeout, final_content, retry_after_seconds,
)


def _tokens(usage: dict, key: str) -> int | None:
    value = usage.get(key)
    return value if type(value) is int and value >= 0 else None


def _http_failure(status: int) -> GenerationError:
    if status in {408, 504, 524}:
        return GenerationTimeout("El proveedor agotó el tiempo de espera.", code="timeout")
    if status in {402, 429}:
        return GenerationError("El proveedor alcanzó su cuota o límite de uso.", code="quota")
    if status >= 500:
        return GenerationError("El proveedor está temporalmente indisponible.", code="provider_unavailable")
    if status in {401, 403, 404}:
        return GenerationError("Comprueba el acceso y la configuración del modelo.", code="provider_configuration")
    return GenerationError("El proveedor rechazó la solicitud de generación.", code="provider_request")


def _record_remote_error(request: GenerationRequest, error: object) -> int | None:
    if not isinstance(error, dict):
        return None
    code = error.get("code")
    if type(code) is int and 100 <= code <= 599:
        request.record_transport(provider_error_code=code)
    status = error.get("status")
    if status in ("UNAVAILABLE", "INTERNAL", "DEADLINE_EXCEEDED", "RESOURCE_EXHAUSTED", "INVALID_ARGUMENT",
                  "PERMISSION_DENIED", "UNAUTHENTICATED", "NOT_FOUND", "FAILED_PRECONDITION", "ABORTED",
                  "CANCELLED", "UNKNOWN"):
        request.record_transport(provider_error_status=status)
    return code if type(code) is int else None


class ExternalProvider:
    provider_name: str

    def __init__(self, model: str, key: SecretStr, timeout: float) -> None:
        self.model_name = model.strip()
        self._key = key
        self.timeout = timeout

    def _payload(self, request: GenerationRequest) -> tuple[str, dict]:
        raise NotImplementedError

    def _headers(self, key: str) -> dict[str, str]:
        raise NotImplementedError

    def _completion(self, envelope: dict, request: GenerationRequest) -> GenerationCompletion:
        raise NotImplementedError

    def complete(self, request: GenerationRequest) -> GenerationCompletion:
        key = self._key.get_secret_value().strip()
        if not key or request.schema is None:
            raise GenerationError("Configura la clave del proveedor y el contrato estructurado.", code="provider_configuration")

        url, payload = self._payload(request)
        if any(key in value for value in (url, json.dumps(payload, ensure_ascii=False))):
            raise GenerationError("La solicitud contiene una credencial del proveedor.", code="provider_configuration")
        if request.capture is not None:
            request.capture["request"] = payload
        try:
            timeout = self.timeout if request.timeout is None else min(request.timeout, self.timeout)
            response = httpx.post(url, json=payload, headers=self._headers(key), timeout=timeout)
        except httpx.TimeoutException as exc:
            request.record_transport(provider_failure_type=type(exc).__name__)
            raise GenerationTimeout("El proveedor agotó el tiempo de espera.", code="timeout",
                                    transient=isinstance(exc, httpx.ConnectTimeout)) from None
        except httpx.HTTPError as exc:
            request.record_transport(provider_failure_type=type(exc).__name__)
            raise GenerationError("El proveedor está temporalmente indisponible.", code="provider_unavailable",
                                  transient=isinstance(exc, httpx.ConnectError)) from None

        request.record_transport(provider_http_status=response.status_code)
        if not response.is_success:
            try:
                _record_remote_error(request, response.json().get("error"))
            except (ValueError, AttributeError):
                pass
            failure = _http_failure(response.status_code)
            if response.status_code in {429, 502, 503}:
                failure.retry_after = retry_after_seconds(response.headers.get("Retry-After"))
                failure.transient = response.status_code != 429 or failure.retry_after is not None
            raise failure
        try:
            envelope = response.json()
            if not isinstance(envelope, dict):
                raise TypeError
            if "error" in envelope:
                code = _record_remote_error(request, envelope["error"])
                raise _http_failure(code if type(code) is int else 502)
            result = self._completion(envelope, request)
        except (ValueError, TypeError, KeyError, AttributeError, IndexError):
            raise GenerationError("El proveedor devolvió una respuesta incompatible.", code="provider_protocol") from None
        visible = (result.text, result.reported_model, result.reported_backend, result.provider_finish_reason)
        if any(value and key in value for value in visible):
            raise GenerationError("La salida contiene una credencial del proveedor.", code="provider_protocol")
        if result.done_reason != "stop":
            raise GenerationError("El proveedor no completó la generación.", result, code="incomplete_generation")
        if result.input_tokens is None or result.output_tokens is None:
            raise GenerationError("El proveedor no informó el uso de tokens.", result, code="provider_protocol")
        if (result.input_tokens > request.context_tokens - request.output_tokens
                or result.output_tokens > request.output_tokens):
            raise GenerationError("El proveedor superó el presupuesto de tokens.", result, code="token_budget")
        if not result.text.strip():
            raise GenerationError("El proveedor devolvió una respuesta vacía.", result, code="incomplete_generation")
        return result


class GeminiProvider(ExternalProvider):
    provider_name = "gemini"

    def _payload(self, request: GenerationRequest) -> tuple[str, dict]:
        if not re.fullmatch(r"gemini-[a-zA-Z0-9.-]+", self.model_name):
            raise GenerationError("Configura un identificador de modelo Gemini.", code="provider_configuration")
        return f"https://generativelanguage.googleapis.com/v1beta/models/{self.model_name}:generateContent", {
            "systemInstruction": {"parts": [{"text": request.system}]},
            "contents": [{"role": "user", "parts": [{"text": request.prompt}]}],
            "generationConfig": {
                "temperature": 0, "candidateCount": 1, "maxOutputTokens": request.output_tokens,
                "responseMimeType": "application/json", "responseJsonSchema": request.schema,
            },
        }

    def _headers(self, key: str) -> dict[str, str]:
        return {"x-goog-api-key": key}

    def _completion(self, envelope: dict, request: GenerationRequest) -> GenerationCompletion:
        candidate = (envelope.get("candidates") or [{}])[0]
        parts = candidate.get("content", {}).get("parts", [])
        block_reason = envelope.get("promptFeedback", {}).get("blockReason")
        reason = candidate.get("finishReason")
        native_reason = reason or block_reason
        text = "".join(part.get("text", "") for part in parts if not part.get("thought"))
        usage = envelope.get("usageMetadata", {})
        visible = _tokens(usage, "candidatesTokenCount")
        thoughts = _tokens(usage, "thoughtsTokenCount") or 0
        return GenerationCompletion(
            final_content(text), _tokens(usage, "promptTokenCount"),
            visible + thoughts if visible is not None else None,
            "stop" if reason == "STOP" else "length" if reason == "MAX_TOKENS" else "blocked" if native_reason else None,
            reported_model=_label(envelope.get("modelVersion")),
            provider_finish_reason=_label(native_reason),
        )


def _label(value: object) -> str | None:
    return value if isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_./: @+-]{1,128}", value) else None


class OpenRouterProvider(ExternalProvider):
    provider_name = "openrouter"

    def _payload(self, request: GenerationRequest) -> tuple[str, dict]:
        if not re.fullmatch(r"[\w.-]+/[\w.-]+(?::free)?", self.model_name) or self.model_name.startswith("openrouter/"):
            raise GenerationError("Configura un modelo explícito de OpenRouter.", code="provider_configuration")
        return "https://openrouter.ai/api/v1/chat/completions", {
            "model": self.model_name, "stream": False, "temperature": 0, "max_tokens": request.output_tokens,
            "messages": [{"role": "system", "content": request.system}, {"role": "user", "content": request.prompt}],
            "response_format": {"type": "json_schema", "json_schema": {
                "name": "normativa_response", "strict": True, "schema": request.schema,
            }},
            "provider": {"require_parameters": True, "allow_fallbacks": False},
        }

    def _headers(self, key: str) -> dict[str, str]:
        return {"Authorization": f"Bearer {key}"}

    def _completion(self, envelope: dict, request: GenerationRequest) -> GenerationCompletion:
        choice = envelope["choices"][0]
        if "error" in choice:
            reason = _label(choice.get("native_finish_reason")) or _label(choice.get("finish_reason"))
            if reason:
                request.record_transport(provider_finish_reason=reason)
            code = _record_remote_error(request, choice["error"])
            raise _http_failure(code if type(code) is int else 502)
        message = choice.get("message", {})
        reason = choice.get("finish_reason")
        if message.get("refusal") or message.get("tool_calls"):
            reason = "blocked"
        usage = envelope.get("usage", {})
        return GenerationCompletion(
            final_content(message.get("content") or ""), _tokens(usage, "prompt_tokens"),
            _tokens(usage, "completion_tokens"), _label(reason),
            reported_model=_label(envelope.get("model")), reported_backend=_label(envelope.get("provider")),
            provider_finish_reason=_label(choice.get("native_finish_reason")) or _label(reason),
        )
