import json

import httpx
import pytest
from pydantic import SecretStr

from normativa.config import Settings
from normativa.generation.generator import NormativeGenerator, _SCHEMA, complete_request
from normativa.generation.providers import GenerationError, GenerationRequest, get_llm_provider
from normativa.retrieval.models import RetrievedChunk
from scripts.diagnosticar_rag import diagnostic_secrets, sanitize

KEY = "synthetic-key-for-provider-testing"
REPLY = json.dumps({
    "status": "complete", "answer": "La custodia dura cuatro jornadas.",
    "used_chunk_ids": ["REF-1"], "abstention_reason": None, "unanswered_parts": [],
})


@pytest.fixture(params=["gemini", "openrouter"])
def config(request):
    model = "gemini-3.1-flash-lite" if request.param == "gemini" else "liquid/lfm-3-1.7b:free"
    return Settings(LLM_PROVIDER=request.param, LLM_MODEL=model, GOOGLE_API_KEY=KEY, OPENROUTER_API_KEY=KEY)


def envelope(config, text=REPLY):
    if config.LLM_PROVIDER == "gemini":
        return {"modelVersion": config.LLM_MODEL + "-001", "candidates": [{"finishReason": "STOP",
                "content": {"parts": [{"text": "razonamiento privado", "thought": True}, {"text": text}]}}],
                "usageMetadata": {"promptTokenCount": 500, "candidatesTokenCount": 35, "thoughtsTokenCount": 7}}
    return {"model": config.LLM_MODEL, "provider": "Simulado", "choices": [{"finish_reason": "stop",
            "message": {"content": text, "reasoning": "razonamiento privado"}}],
            "usage": {"prompt_tokens": 500, "completion_tokens": 42}}


def test_legacy_pipeline_and_transport(config, monkeypatch):
    def post(url, *, json, headers, timeout):
        assert KEY in next(iter(headers.values()))
        assert KEY not in str(json) and KEY not in url
        assert "tools" not in json and "plugins" not in json
        if config.LLM_PROVIDER == "gemini":
            assert url.endswith(config.LLM_MODEL + ":generateContent")
            opts = json["generationConfig"]
            assert opts["responseJsonSchema"] == _SCHEMA
            assert opts["maxOutputTokens"] == config.RAG_OUTPUT_TOKENS
        else:
            assert url == "https://openrouter.ai/api/v1/chat/completions"
            assert json["model"] == config.LLM_MODEL
            assert json["provider"] == {"require_parameters": True, "allow_fallbacks": False}
            assert json["response_format"]["json_schema"]["schema"] == _SCHEMA
            assert json["max_tokens"] == config.RAG_OUTPUT_TOKENS
        return httpx.Response(200, json=envelope(config), request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", post)
    generator = NormativeGenerator(config=config, capture_request=True)
    chunk = RetrievedChunk("c1", "v1", 1, {}, "La custodia dura cuatro jornadas.", "Artículo 1")
    metrics = {}
    result = generator.generate("¿Cuánto dura la custodia?", [chunk], metrics=metrics)
    assert result.used_chunk_ids == ["c1"]
    assert metrics["reported_model"] and metrics["input_tokens"] == 500 and metrics["output_tokens"] == 42
    assert metrics["reserved_schema_tokens"] > 0
    assert KEY not in str(metrics) and "razonamiento privado" not in str(metrics)


@pytest.mark.parametrize(("http_status", "code"), [(429, "quota"), (402, "quota"), (504, "timeout"),
                                                  (503, "provider_unavailable"), (403, "provider_configuration")])
def test_http_failure_does_not_export_error_body(config, monkeypatch, http_status, code):
    monkeypatch.setattr(httpx, "post", lambda *a, **kw: httpx.Response(http_status, json={"error": {"message": KEY}}))
    metrics = {}
    request = GenerationRequest("sistema", "pregunta", _SCHEMA, 10240, 1400, capture=metrics)
    with pytest.raises(GenerationError) as error:
        complete_request(get_llm_provider(config), request, {}, metrics, "generation_ms")
    assert error.value.code == code and KEY not in str(error.value) and KEY not in str(metrics)


def test_incomplete_and_budget(config, monkeypatch):
    payload = envelope(config)
    monkeypatch.setattr(httpx, "post", lambda *a, **kw: httpx.Response(200, json=payload))
    provider = get_llm_provider(config)
    request = GenerationRequest("sistema", "pregunta", _SCHEMA, 100, 50)
    with pytest.raises(GenerationError) as error:
        provider.complete(request)
    assert error.value.code == "token_budget"
    if config.LLM_PROVIDER == "gemini":
        payload["candidates"][0]["finishReason"] = "MAX_TOKENS"
    else:
        payload["choices"][0]["finish_reason"] = "length"
    with pytest.raises(GenerationError, match="no completó") as error:
        provider.complete(request)
    assert error.value.completion.done_reason == "length"


def test_timeout_and_secrets(config, monkeypatch):
    def timeout(*args, **kwargs):
        raise httpx.ReadTimeout(KEY)

    monkeypatch.setattr(httpx, "post", timeout)
    request = GenerationRequest("sistema", "pregunta", _SCHEMA, 10240, 1400)
    with pytest.raises(GenerationError) as error:
        get_llm_provider(config).complete(request)
    assert error.value.code == "timeout" and KEY not in str(error.value)
    assert KEY not in repr(config)
    assert KEY not in sanitize(KEY, diagnostic_secrets(config))


@pytest.mark.parametrize("model", ["openrouter/free", "openrouter/auto", "vendor/model:online"])
def test_openrouter_rejects_dynamic_or_web_models(model):
    provider = get_llm_provider(Settings(LLM_PROVIDER="openrouter", LLM_MODEL=model, OPENROUTER_API_KEY=KEY))
    with pytest.raises(GenerationError, match="modelo explícito"):
        provider.complete(GenerationRequest("sistema", "pregunta", _SCHEMA, 10240, 1400))


def test_missing_credentials_do_not_send_request(config, monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("Se intentó una llamada sin credenciales")

    monkeypatch.setattr(httpx, "post", unexpected)
    provider = get_llm_provider(config.model_copy(update={
        "GOOGLE_API_KEY": SecretStr(""),
        "OPENROUTER_API_KEY": SecretStr(""),
    }))
    with pytest.raises(GenerationError) as error:
        provider.complete(GenerationRequest("sistema", "pregunta", _SCHEMA, 10240, 1400))
    assert error.value.code == "provider_configuration"


def test_openrouter_embedded_quota_error(monkeypatch):
    monkeypatch.setattr(httpx, "post", lambda *a, **kw: httpx.Response(
        200, json={"choices": [{"finish_reason": "error", "error": {"code": 429, "message": KEY}}]}))
    provider = get_llm_provider(Settings(
        LLM_PROVIDER="openrouter", LLM_MODEL="liquid/lfm-3-1.7b:free", OPENROUTER_API_KEY=KEY,
    ))
    metrics = {}
    request = GenerationRequest("sistema", "pregunta", _SCHEMA, 10240, 1400)
    with pytest.raises(GenerationError) as error:
        complete_request(provider, request, {}, metrics, "generation_ms")
    assert error.value.code == "quota" and KEY not in str(error.value)
    assert metrics == {"provider_http_status": 200, "provider_error_code": 429,
                       "provider_finish_reason": "error"}


def test_remote_status_and_transport_without_private_capture(config, monkeypatch):
    provider = get_llm_provider(config)
    metrics = {}
    request = GenerationRequest("sistema", "pregunta", _SCHEMA, 10240, 1400)
    monkeypatch.setattr(httpx, "post", lambda *a, **kw: httpx.Response(
        503, json={"error": {"code": 503, "status": "UNAVAILABLE", "message": KEY}}))
    with pytest.raises(GenerationError, match="indisponible"):
        complete_request(provider, request, {}, metrics, "generation_ms")
    assert metrics == {"provider_http_status": 503, "provider_error_code": 503,
                       "provider_error_status": "UNAVAILABLE"}

    def offline(*args, **kwargs):
        raise httpx.ConnectError(KEY)

    monkeypatch.setattr(httpx, "post", offline)
    metrics = {}
    with pytest.raises(GenerationError, match="indisponible"):
        complete_request(provider, request, {}, metrics, "generation_ms")
    assert metrics == {"provider_failure_type": "ConnectError"}


def test_private_capture_retains_only_structure(config, monkeypatch):
    raw = json.dumps({"status": "out_of_scope", "answer": "", "used_chunk_ids": [],
                      "unanswered_parts": ["dato sensible simulado"], "abstention_reason": "Nombre y apellidos",
                      "identificador personal": "private value"})
    monkeypatch.setattr(httpx, "post", lambda *a, **kw: httpx.Response(200, json=envelope(config, raw)))
    request = GenerationRequest("sistema", "pregunta", _SCHEMA, 10240, 1400, capture_redacted_response=True)
    metrics = {}
    complete_request(get_llm_provider(config), request, {}, metrics, "generation_ms")
    assert metrics["redacted_original_response"] == {
        "format": "json_object", "extra_field_count": 1,
        "fields": {"status": "out_of_scope", "answer": "", "used_chunk_ids": [],
                   "unanswered_parts": ["[valor omitido]"], "abstention_reason": "[texto omitido]"},
    }
    assert KEY not in str(metrics) and "Nombre" not in str(metrics)


@pytest.mark.parametrize(("status", "header", "transient", "delay"), [
    (429, "3", True, 3),
    (429, None, False, None),
    (429, "-3", False, None),
    (402, "3", False, None),
    (502, None, True, None),
    (503, "3", True, 3),
    (500, None, False, None),
    (403, "3", False, None),
])
def test_retry_classification_uses_status_and_sanitized_retry_after(config, monkeypatch, status, header, transient, delay):
    def post(*args, **kwargs):
        assert kwargs["timeout"] == 2
        headers = {"Retry-After": header} if header is not None else {}
        return httpx.Response(status, headers=headers, json={"error": {"message": KEY}})

    monkeypatch.setattr(httpx, "post", post)
    request = GenerationRequest("sistema", "pregunta", _SCHEMA, 10240, 1400, timeout=2)
    with pytest.raises(GenerationError) as exc:
        get_llm_provider(config).complete(request)
    assert exc.value.transient is transient
    assert exc.value.retry_after == delay
    assert KEY not in str(exc.value)


@pytest.mark.parametrize(("failure", "transient", "code"), [
    (httpx.ConnectError, True, "provider_unavailable"),
    (httpx.ConnectTimeout, True, "timeout"),
    (httpx.ReadTimeout, False, "timeout"),
    (httpx.WriteError, False, "provider_unavailable"),
])
def test_retry_classification_distinguishes_uncertain_delivery(config, monkeypatch, failure, transient, code):
    def post(*args, **kwargs):
        raise failure(KEY)

    monkeypatch.setattr(httpx, "post", post)
    request = GenerationRequest("sistema", "pregunta", _SCHEMA, 10240, 1400)
    with pytest.raises(GenerationError) as exc:
        get_llm_provider(config).complete(request)
    assert (exc.value.code, exc.value.transient) == (code, transient)
    assert KEY not in str(exc.value)
