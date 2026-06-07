"""Provider-agnostic LLM client with retry, cost tracking, and structured output.

Usage:
    from llm import LLMClient

    client = LLMClient()
    response = client.chat(
        messages=[{"role": "user", "content": "Hello"}],
        model="claude-4-5-sonnet",
        max_tokens=1000,
    )
    print(response.content)
    print(f"Cost: ${response.cost:.6f}, Tokens: {response.total_tokens}")
"""

import json
import logging
import os
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent
PRICING_FILE = BASE_DIR / "cost" / "pricing.json"


class ProviderType(Enum):
    ANTHROPIC = "anthropic"
    OPENAI = "openai"
    XAI = "xai"
    GROQ = "groq"


@dataclass
class ModelProvider:
    provider: ProviderType
    model_name: str
    input_price_per_mtok: float
    output_price_per_mtok: float


@dataclass
class LLMResponse:
    content: str
    model: str
    provider: ProviderType
    input_tokens: int
    output_tokens: int
    total_tokens: int
    cost: float
    latency_ms: float
    finish_reason: str
    iso_timestamp: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


class LLMError(Exception):
    def __init__(self, message: str, status_code: Optional[int] = None,
                 retryable: bool = False):
        self.status_code = status_code
        self.retryable = retryable
        super().__init__(message)


class LLMClient:
    """Provider-agnostic LLM client. Supports Anthropic, OpenAI, xAI/Grok, and Groq.

    Configuration order (lowest to highest priority):
    1. Environment variables
    2. Constructor arguments
    3. Explicit call to configure()

    Environment variables:
        ANTHROPIC_API_KEY  (for Claude models)
        OPENAI_API_KEY     (for GPT models)
        XAI_API_KEY        (for Grok models, uses OpenAI-compatible endpoint)
        GROQ_API_KEY       (for Groq LPU inference)
        NEXUS_LLM_PROVIDER  (default: anthropic; options: anthropic, openai, xai, groq)
        NEXUS_LLM_MODEL     (default depends on provider)
    """

    _instance = None

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self, api_key: Optional[str] = None,
                 provider: Optional[ProviderType] = None,
                 default_model: Optional[str] = None):
        if hasattr(self, "_initialized"):
            return
        self._initialized = True
        self._pricing: dict[str, dict[str, float]] = {}
        self._load_pricing()

        api_key = (api_key
                   or os.environ.get("ANTHROPIC_API_KEY")
                   or os.environ.get("OPENAI_API_KEY")
                   or os.environ.get("XAI_API_KEY")
                   or os.environ.get("GROQ_API_KEY"))

        provider_str = provider or os.environ.get("NEXUS_LLM_PROVIDER", "anthropic")

        self.provider: ProviderType
        if isinstance(provider_str, ProviderType):
            self.provider = provider_str
        else:
            self.provider = ProviderType(provider_str.lower())

        env_model = os.environ.get("NEXUS_LLM_MODEL")
        if not env_model and self.provider == ProviderType.XAI:
            env_model = "grok-3"
        elif not env_model and self.provider == ProviderType.OPENAI:
            env_model = "gpt-5-mini"
        elif not env_model and self.provider == ProviderType.GROQ:
            env_model = "llama-3.3-70b-versatile"

        self.default_model = (
            default_model or env_model or "claude-4-5-sonnet-20250514"
        )

        self._api_key = api_key
        self._anthropic_client = None
        self._openai_client = None
        self._compat_base_urls = {
            ProviderType.XAI: "https://api.x.ai/v1",
            ProviderType.GROQ: "https://api.groq.com/openai/v1",
        }
        self._total_cost: float = 0.0
        self._call_count: int = 0

    def _load_pricing(self) -> None:
        if PRICING_FILE.exists():
            with open(PRICING_FILE) as f:
                raw = json.load(f)
            if isinstance(raw, dict) and "models" in raw:
                models = raw["models"]
            else:
                models = raw
            self._pricing = {}
            for name, cfg in models.items():
                self._pricing[name] = {
                    "input": cfg.get("input_cost_per_1k", 0.003) * 1000,
                    "output": cfg.get("output_cost_per_1k", 0.015) * 1000,
                    "provider": cfg.get("provider", "unknown"),
                    "context_window": cfg.get("context_window", 128000),
                    "tier": cfg.get("tier", "standard"),
                }
        else:
            logger.warning("Pricing file not found, using defaults")
            self._pricing = {}

    def configure(self, *, api_key: Optional[str] = None,
                  provider: Optional[ProviderType] = None,
                  default_model: Optional[str] = None) -> None:
        if api_key:
            self._api_key = api_key
            self._anthropic_client = None
            self._openai_client = None
        if provider:
            self.provider = provider
        if default_model:
            self.default_model = default_model

    def _get_model_info(self, model_name: str) -> ModelProvider:
        pricing = self._pricing.get(model_name)
        if pricing:
            inp = pricing.get("input", 3.0)
            out = pricing.get("output", 15.0)
        else:
            logger.warning(f"Unknown model {model_name}, using default pricing")
            inp, out = 3.0, 15.0

        if model_name.startswith("claude"):
            return ModelProvider(ProviderType.ANTHROPIC, model_name, inp, out)
        if model_name.startswith("gpt"):
            return ModelProvider(ProviderType.OPENAI, model_name, inp, out)
        if model_name.startswith("grok"):
            return ModelProvider(ProviderType.XAI, model_name, inp, out)
        if model_name.startswith(("llama", "mixtral", "gemma")):
            return ModelProvider(ProviderType.GROQ, model_name, inp, out)
        return ModelProvider(self.provider, model_name, inp, out)

    def _ensure_anthropic(self):
        if self._anthropic_client is not None:
            return
        try:
            import anthropic
        except ImportError:
            raise LLMError(
                "anthropic package not installed. Run: pip install anthropic",
                retryable=False,
            )
        if not self._api_key:
            raise LLMError(
                "ANTHROPIC_API_KEY not set. Set it via env var or configure()",
                retryable=False,
            )
        self._anthropic_client = anthropic.Anthropic(api_key=self._api_key)

    def _ensure_openai(self):
        if self._openai_client is not None:
            return
        try:
            import openai
        except ImportError:
            raise LLMError(
                "openai package not installed. Run: pip install openai",
                retryable=False,
            )
        if not self._api_key:
            raise LLMError(
                "OPENAI_API_KEY not set. Set it via env var or configure()",
                retryable=False,
            )
        self._openai_client = openai.OpenAI(api_key=self._api_key)

    def chat(
        self,
        messages: list[dict[str, Any]],
        model: Optional[str] = None,
        max_tokens: int = 4096,
        temperature: float = 0.0,
        system: Optional[str] = None,
        json_mode: bool = False,
        max_retries: int = 3,
        timeout_s: int = 120,
    ) -> LLMResponse:
        model = model or self.default_model
        model_info = self._get_model_info(model)

        provider_for_call = model_info.provider
        model_name = model_info.model_name

        if provider_for_call == ProviderType.ANTHROPIC:
            return self._call_anthropic(
                messages, model_name, max_tokens, temperature,
                system, json_mode, max_retries, timeout_s,
            )
        elif provider_for_call in (ProviderType.XAI, ProviderType.GROQ):
            return self._call_openai_compat(
                messages, model_name, max_tokens, temperature,
                system, json_mode, max_retries, timeout_s,
                provider=provider_for_call,
            )
        else:
            return self._call_openai(
                messages, model_name, max_tokens, temperature,
                system, json_mode, max_retries, timeout_s,
            )

    def _call_anthropic(
        self,
        messages: list[dict],
        model: str,
        max_tokens: int,
        temperature: float,
        system: Optional[str],
        json_mode: bool,
        max_retries: int,
        timeout_s: int,
    ) -> LLMResponse:
        self._ensure_anthropic()
        client = self._anthropic_client

        kwargs: dict[str, Any] = {
            "model": model,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "messages": messages,
            "timeout": timeout_s,
        }
        if system:
            kwargs["system"] = system
        if json_mode:
            kwargs["extra_headers"] = {"anthropic-beta": "max-tokens-3-5-sonnet-2024-07-15"}

        last_error: Optional[Exception] = None
        for attempt in range(max_retries + 1):
            try:
                start = time.monotonic()
                response = client.messages.create(**kwargs)
                latency_ms = (time.monotonic() - start) * 1000

                content = ""
                for block in response.content:
                    if block.type == "text":
                        content += block.text

                input_tokens = response.usage.input_tokens
                output_tokens = response.usage.output_tokens

                cost = self._compute_cost(model, input_tokens, output_tokens)
                self._total_cost += cost
                self._call_count += 1

                return LLMResponse(
                    content=content,
                    model=model,
                    provider=ProviderType.ANTHROPIC,
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    total_tokens=input_tokens + output_tokens,
                    cost=cost,
                    latency_ms=round(latency_ms, 2),
                    finish_reason=response.stop_reason or "end_turn",
                )

            except Exception as e:
                last_error = e
                status = getattr(e, "status_code", None) or getattr(e, "status", None)

                is_retryable = self._is_retryable(status, e)
                if is_retryable and attempt < max_retries:
                    wait = 2 ** attempt + (hash(str(e)) % 100) / 100
                    logger.warning(
                        f"Anthropic API error (attempt {attempt + 1}/{max_retries + 1}): "
                        f"{e}. Retrying in {wait:.2f}s"
                    )
                    time.sleep(wait)
                    continue

                error_msg = self._format_error(e, model, provider="Anthropic")
                raise LLMError(error_msg, status_code=status, retryable=is_retryable) from e

        raise LLMError(f"Max retries ({max_retries}) exceeded", retryable=False)

    def _call_openai(
        self,
        messages: list[dict],
        model: str,
        max_tokens: int,
        temperature: float,
        system: Optional[str],
        json_mode: bool,
        max_retries: int,
        timeout_s: int,
    ) -> LLMResponse:
        self._ensure_openai()
        client = self._openai_client

        msgs = list(messages)
        if system:
            msgs.insert(0, {"role": "system", "content": system})

        kwargs: dict[str, Any] = {
            "model": model,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "messages": msgs,
            "timeout": timeout_s,
        }
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}

        last_error: Optional[Exception] = None
        for attempt in range(max_retries + 1):
            try:
                start = time.monotonic()
                response = client.chat.completions.create(**kwargs)
                latency_ms = (time.monotonic() - start) * 1000

                choice = response.choices[0]
                content = choice.message.content or ""

                usage = response.usage
                input_tokens = usage.prompt_tokens if usage else 0
                output_tokens = usage.completion_tokens if usage else 0

                cost = self._compute_cost(model, input_tokens, output_tokens)
                self._total_cost += cost
                self._call_count += 1

                return LLMResponse(
                    content=content,
                    model=model,
                    provider=ProviderType.OPENAI,
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    total_tokens=input_tokens + output_tokens,
                    cost=cost,
                    latency_ms=round(latency_ms, 2),
                    finish_reason=choice.finish_reason or "stop",
                )

            except Exception as e:
                last_error = e
                status = getattr(e, "status_code", None) or getattr(e, "status", None)

                is_retryable = self._is_retryable(status, e)
                if is_retryable and attempt < max_retries:
                    wait = 2 ** attempt + (hash(str(e)) % 100) / 100
                    logger.warning(
                        f"OpenAI API error (attempt {attempt + 1}/{max_retries + 1}): "
                        f"{e}. Retrying in {wait:.2f}s"
                    )
                    time.sleep(wait)
                    continue

                error_msg = self._format_error(e, model, provider="OpenAI")
                raise LLMError(error_msg, status_code=status, retryable=is_retryable) from e

        raise LLMError(f"Max retries ({max_retries}) exceeded", retryable=False)

    def _call_openai_compat(
        self,
        messages: list[dict],
        model: str,
        max_tokens: int,
        temperature: float,
        system: Optional[str],
        json_mode: bool,
        max_retries: int,
        timeout_s: int,
        provider: ProviderType,
    ) -> LLMResponse:
        base_url = self._compat_base_urls.get(provider)
        if not base_url:
            raise LLMError(f"Unknown OpenAI-compatible provider: {provider}")
        env_var = f"{provider.value.upper()}_API_KEY"
        provider_label = provider.value.upper()

        key = self._api_key or os.environ.get(env_var)
        if not key:
            raise LLMError(
                f"{env_var} not set. Set it via env var or configure()",
                retryable=False,
            )

        try:
            import httpx
        except ImportError:
            raise LLMError(
                "httpx package not installed. Run: pip install httpx",
                retryable=False,
            )

        msgs = list(messages)
        if system:
            msgs.insert(0, {"role": "system", "content": system})

        headers = {
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
        }
        body: dict[str, Any] = {
            "model": model,
            "messages": msgs,
            "max_tokens": max_tokens,
            "temperature": temperature,
        }
        if json_mode:
            body["response_format"] = {"type": "json_object"}

        last_error: Optional[Exception] = None
        for attempt in range(max_retries + 1):
            try:
                with httpx.Client(timeout=timeout_s) as hclient:
                    start = time.monotonic()
                    response = hclient.post(
                        f"{base_url}/chat/completions",
                        headers=headers,
                        json=body,
                    )
                    latency_ms = (time.monotonic() - start) * 1000

                if response.status_code != 200:
                    status = response.status_code
                    error_text = response.text[:300]
                    is_retryable = status == 429 or status >= 500
                    if is_retryable and attempt < max_retries:
                        wait = 2 ** attempt + (hash(model) % 100) / 100
                        logger.warning(
                            f"{provider_label} API error ({status}) attempt "
                            f"{attempt + 1}: {error_text}. Retrying in {wait:.2f}s"
                        )
                        time.sleep(wait)
                        continue
                    msg = (f"{provider_label} API error ({status}): {error_text}"
                           if not is_retryable
                           else f"{provider_label} max retries ({max_retries}) exceeded")
                    raise LLMError(
                        msg, status_code=status, retryable=is_retryable
                    )

                data = response.json()
                choice = data["choices"][0]
                content = choice["message"].get("content") or ""
                usage = data.get("usage", {})
                input_tokens = usage.get("prompt_tokens", 0)
                output_tokens = usage.get("completion_tokens", 0)

                cost = self._compute_cost(model, input_tokens, output_tokens)
                self._total_cost += cost
                self._call_count += 1

                return LLMResponse(
                    content=content,
                    model=model,
                    provider=provider,
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    total_tokens=input_tokens + output_tokens,
                    cost=cost,
                    latency_ms=round(latency_ms, 2),
                    finish_reason=choice.get("finish_reason", "stop"),
                )

            except LLMError:
                raise
            except Exception as e:
                last_error = e
                is_retryable = "timeout" in str(e).lower() or "connection" in str(e).lower()
                if is_retryable and attempt < max_retries:
                    wait = 2 ** attempt + (hash(str(e)) % 100) / 100
                    time.sleep(wait)
                    continue
                raise LLMError(
                    f"{provider_label} request failed: {str(e)[:300]}",
                    retryable=False,
                ) from e

        raise LLMError(
            f"{provider_label} max retries ({max_retries}) exceeded",
            retryable=False,
        )

    def _is_retryable(self, status: Optional[int], error: Exception) -> bool:
        error_str = str(error).lower()
        if status == 429:
            return True
        if status and status >= 500:
            return True
        if "rate_limit" in error_str or "rate limit" in error_str:
            return True
        if "timeout" in error_str or "timed out" in error_str:
            return True
        if "overloaded" in error_str:
            return True
        if "service_unavailable" in error_str:
            return True
        return False

    def _compute_cost(self, model: str, input_tokens: int, output_tokens: int) -> float:
        pricing = self._pricing.get(model, {})
        input_price = pricing.get("input", 3.0) / 1_000_000
        output_price = pricing.get("output", 15.0) / 1_000_000
        return round(input_tokens * input_price + output_tokens * output_price, 8)

    def _format_error(self, error: Exception, model: str, provider: str) -> str:
        error_str = str(error)
        status = getattr(error, "status_code", None) or getattr(error, "status", None)

        if status == 401:
            return f"{provider} API key is invalid or missing (401)"
        if status == 403:
            return f"{provider} API key lacks permission for model {model} (403)"
        if status == 429:
            return f"{provider} rate limit exceeded for {model} (429)"
        if status == 400:
            return f"{provider} bad request for {model}: {error_str[:200]} (400)"
        if status and status >= 500:
            return f"{provider} server error for {model}: {error_str[:200]} ({status})"
        if "timeout" in error_str.lower():
            return f"{provider} request timed out for {model}"
        return f"{provider} error for {model}: {error_str[:300]}"

    def chat_structured(
        self,
        messages: list[dict[str, Any]],
        output_schema: dict[str, Any],
        model: Optional[str] = None,
        system: Optional[str] = None,
        max_retries: int = 2,
    ) -> dict[str, Any]:
        system_prompt = system or ""
        if output_schema:
            schema_hint = (
                f"\n\nYou MUST respond with valid JSON matching this schema:\n"
                f"{json.dumps(output_schema, indent=2)}\n"
                f"Return ONLY the JSON object, no other text."
            )
            system_prompt += schema_hint

        response = self.chat(
            messages=messages,
            model=model,
            system=system_prompt or None,
            json_mode=True,
            temperature=0.0,
            max_retries=max_retries,
        )

        for attempt in range(max_retries + 1):
            try:
                return json.loads(response.content)
            except json.JSONDecodeError:
                if attempt < max_retries:
                    retry_msg = (
                        f"Your previous response was not valid JSON. "
                        f"Return ONLY a valid JSON object matching this schema:\n"
                        f"{json.dumps(output_schema, indent=2)}"
                    )
                    messages = messages + [
                        {"role": "assistant", "content": response.content},
                        {"role": "user", "content": retry_msg},
                    ]
                    response = self.chat(
                        messages=messages,
                        model=model,
                        system=system_prompt or None,
                        json_mode=True,
                        temperature=0.0,
                    )
                    continue
                raise LLMError(
                    f"Failed to parse structured output as JSON after {max_retries} retries",
                    retryable=False,
                )

        return json.loads(response.content)

    def total_cost(self) -> float:
        return round(self._total_cost, 6)

    def call_count(self) -> int:
        return self._call_count

    def reset_stats(self) -> None:
        self._total_cost = 0.0
        self._call_count = 0
