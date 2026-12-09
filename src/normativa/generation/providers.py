"""Interfaz de generación y proveedores locales."""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from functools import lru_cache
from typing import Literal, Protocol

import httpx
from pydantic import BaseModel, ValidationError

from normativa.config import Settings


class GenerationError(RuntimeError):
    """Fallo técnico de generación, con mediciones cuando el servidor respondió."""

    def __init__(
        self, message: str, completion: GenerationCompletion | None = None, *, code: str = "generation_error",
        violations: list[dict] | None = None,
        transient: bool = False, retry_after: float | None = None,
    ) -> None:
        super().__init__(message)
        self.completion = completion
        self.code = code
        self.violations = violations or []
        self.transient = transient
        self.retry_after = retry_after


class GenerationTimeout(GenerationError):
    """El proveedor agotó su tiempo de espera."""


def retry_after_seconds(value: str | None) -> float | None:
    if not value:
        return None
    value = value.strip()
    if re.fullmatch(r"[0-9]+", value):
        return float(value)
    try:
        target = parsedate_to_datetime(value)
        if target.tzinfo is not None:
            return max(0.0, (target - datetime.now(timezone.utc)).total_seconds())
    except (ValueError, TypeError, OverflowError):
        pass
    return None


@dataclass(frozen=True)
class GenerationRequest:
    system: str
    prompt: str
    schema: dict | None
    context_tokens: int
    output_tokens: int
    capture: dict | None = None
    timeout: float | None = None
    telemetry: dict | None = None
    capture_redacted_response: bool = False

    def record_transport(self, **values: int | str) -> None:
        if self.telemetry is not None:
            self.telemetry.update(values)
        if self.capture is not None and self.capture is not self.telemetry:
            self.capture.update(values)

    def ollama_payload(self, model: str) -> dict:
        return {
            "model": model, "stream": False, "truncate": False,
            **({"format": self.schema} if self.schema is not None else {}),
            "messages": [{"role": "system", "content": self.system}, {"role": "user", "content": self.prompt}],
            "options": {"num_ctx": self.context_tokens, "num_predict": self.output_tokens, "temperature": 0},
        }


@dataclass(frozen=True)
class GenerationCompletion:
    text: str
    input_tokens: int | None
    output_tokens: int | None
    done_reason: str | None
    provider_metrics: dict | None = None
    reported_model: str | None = None
    reported_backend: str | None = None
    provider_finish_reason: str | None = None


class LLMProvider(Protocol):
    @property
    def provider_name(self) -> str: ...
    @property
    def model_name(self) -> str: ...
    def complete(self, request: GenerationRequest) -> str | GenerationCompletion: ...


class _OllamaMessage(BaseModel):
    content: str


class _OllamaResponse(BaseModel):
    message: _OllamaMessage
    done: bool
    done_reason: str | None = None
    prompt_eval_count: int | None = None
    eval_count: int | None = None


@lru_cache(maxsize=8)
def ollama_supports_thinking(base_url: str, model: str) -> bool:
    response = httpx.post(f"{base_url.rstrip('/')}/api/show", json={"model": model}, timeout=10)
    response.raise_for_status()
    return "thinking" in response.json().get("capabilities", [])


_THINK_BLOCK = re.compile(r"<(?:think|thinking|reasoning)\b[^>]*>.*?(?:</(?:think|thinking|reasoning)>|\Z)",
                          re.I | re.S)
_THINK_CLOSE = re.compile(r"</(?:think|thinking|reasoning)>", re.I)


def final_content(text: str) -> str:
    cleaned = _THINK_BLOCK.sub("", text)
    return _THINK_CLOSE.split(cleaned)[-1] if _THINK_CLOSE.search(cleaned) else cleaned


class OllamaProvider:
    provider_name = "ollama"

    def __init__(
        self, model: str, base_url: str, timeout: float,
        thinking: Literal["default", "off", "on"] = "default",
    ) -> None:
        self.model_name = model
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.thinking = thinking

    def complete(self, request: GenerationRequest) -> GenerationCompletion:
        payload = request.ollama_payload(self.model_name)
        thinking = {"requested": self.thinking, "supported": None, "explicitly_applied": None}
        if request.capture is not None:
            request.capture["thinking_configuration"] = thinking
            request.capture.pop("request", None)
        if self.thinking != "default":
            try:
                supported = ollama_supports_thinking(self.base_url, self.model_name)
            except (httpx.HTTPError, ValueError, TypeError) as exc:
                raise GenerationError("No se pudo consultar la capacidad Thinking.", code="thinking_capability") from exc
            thinking.update(supported=supported, explicitly_applied=False)
            if not supported:
                raise GenerationError("El modelo no admite Thinking configurable.", code="thinking_unsupported")
            payload["think"] = self.thinking == "on"
        if request.capture is not None:
            request.capture["request"] = payload
        try:
            timeout = self.timeout if request.timeout is None else min(request.timeout, self.timeout)
            response = httpx.post(f"{self.base_url}/api/chat", json=payload, timeout=timeout)
        except httpx.TimeoutException as exc:
            request.record_transport(provider_failure_type=type(exc).__name__)
            raise GenerationTimeout("Ollama agotó el tiempo de espera.", code="timeout",
                                    transient=isinstance(exc, httpx.ConnectTimeout)) from exc
        except httpx.HTTPError as exc:
            request.record_transport(provider_failure_type=type(exc).__name__)
            raise GenerationError("Falló la comunicación con Ollama.", code="provider_communication",
                                  transient=isinstance(exc, httpx.ConnectError)) from exc

        request.record_transport(provider_http_status=response.status_code)
        if response.status_code in {429, 502, 503}:
            status = response.status_code
            delay = retry_after_seconds(response.headers.get("Retry-After"))
            raise GenerationError(
                f"Ollama devolvió HTTP {status}.", code="quota" if status == 429 else "provider_communication",
                transient=status != 429 or delay is not None, retry_after=delay,
            )
        if response.status_code in {401, 403, 404}:
            raise GenerationError("Comprueba el acceso y la configuración del modelo.", code="provider_configuration")
        if response.status_code in {408, 504}:
            raise GenerationTimeout("Ollama agotó el tiempo de espera.", code="timeout")
        try:
            response.raise_for_status()
        except httpx.HTTPError as exc:
            if request.capture is not None:
                try:
                    error = response.json()
                    if isinstance(error, dict) and isinstance(error.get("error"), str):
                        request.capture["provider_response"] = {"error": final_content(error["error"])}
                except ValueError:
                    pass
            raise GenerationError(f"Ollama devolvió HTTP {response.status_code}.", code="provider_communication") from exc
        try:
            envelope = response.json()
            if not isinstance(envelope, dict):
                raise ValueError("Sobre fuera del formato esperado.")
        except ValueError as exc:
            raise GenerationError("Ollama devolvió un sobre JSON inválido.", code="provider_protocol") from exc

        fields = ("load_duration", "prompt_eval_duration", "eval_duration", "total_duration",
                  "prompt_eval_count", "eval_count")
        provider_metrics = {
            key: envelope[key] for key in fields if type(envelope.get(key)) is int and envelope[key] >= 0
        }
        message = envelope.get("message")
        if isinstance(message, dict):
            thinking["reasoning_present"] = bool(message.get("thinking"))
            if isinstance(message.get("content"), str):
                reasoning_in_content = final_content(message["content"]) != message["content"]
                thinking["reasoning_present"] |= reasoning_in_content
                message["content"] = final_content(message["content"])
            message.pop("thinking", None)
        if self.thinking != "default":
            thinking["explicitly_applied"] = True
        if request.capture is not None:
            request.capture["provider_response"] = {
                **{key: envelope[key] for key in ("model", "created_at", "done", "done_reason")
                   if isinstance(envelope.get(key), (str, bool))},
                **provider_metrics,
                "message": {key: message[key] for key in ("role", "content")
                            if isinstance(message, dict) and isinstance(message.get(key), str)},
            }
        try:
            result = _OllamaResponse.model_validate(envelope)
        except ValidationError as exc:
            raise GenerationError("Ollama devolvió un sobre incompatible con /api/chat.", code="provider_protocol") from exc

        completion = GenerationCompletion(
            result.message.content, result.prompt_eval_count, result.eval_count, result.done_reason, provider_metrics,
        )
        if not result.done or result.done_reason not in {None, "stop"}:
            raise GenerationError("Ollama dejó la generación incompleta.", completion, code="incomplete_generation")
        if (
            (result.prompt_eval_count is not None
             and result.prompt_eval_count > request.context_tokens - request.output_tokens)
            or (result.eval_count is not None and result.eval_count > request.output_tokens)
        ):
            raise GenerationError("Ollama superó el presupuesto de tokens.", completion, code="token_budget")
        return completion


class SimulatedLLMProvider:
    """Simulación configurable para pruebas sin servidor generativo."""

    provider_name = "simulated"
    model_name = "simulated"

    def __init__(
        self,
        response: str = (
            '{"status":"insufficient_evidence","answer":"","used_chunk_ids":[],'
            '"abstention_reason":"Sin evidencia suficiente.","unanswered_parts":[]}'
        ),
    ) -> None:
        self.response = response

    def complete(self, request: GenerationRequest) -> str:
        return self.response


def get_llm_provider(config: Settings, *, for_contextualization: bool = False) -> LLMProvider:
    provider = config.LLM_PROVIDER.strip().lower()
    if provider == "ollama":
        return OllamaProvider(config.LLM_MODEL, config.OLLAMA_BASE_URL, config.LLM_TIMEOUT_SECONDS,
                              config.LLM_THINKING)
    if provider in {"simulated", "mock"}:
        return SimulatedLLMProvider()
    if provider in {"gemini", "openrouter"}:
        from normativa.generation.external import GeminiProvider, OpenRouterProvider

        if not for_contextualization and (config.RAG_GENERATION_CONTRACT != "legacy" or (provider == "openrouter" and config.RAG_VERIFICATION_ENABLED)):
            raise GenerationError("El proveedor externo requiere legacy; OpenRouter no admite verificación.",
                                  code="provider_configuration")
        if provider == "gemini":
            return GeminiProvider(config.LLM_MODEL, config.GOOGLE_API_KEY, config.LLM_TIMEOUT_SECONDS)
        return OpenRouterProvider(config.LLM_MODEL, config.OPENROUTER_API_KEY, config.LLM_TIMEOUT_SECONDS)
    raise GenerationError(f"Proveedor generativo desconocido: {provider}")
