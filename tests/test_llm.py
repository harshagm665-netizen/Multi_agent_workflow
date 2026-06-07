"""Targeted tests for LLM client core paths (config, cost, pricing, singleton)."""

import json
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from llm import LLMClient, LLMError, LLMResponse, ProviderType


class TestLLMResponse:
    def test_create_response(self):
        r = LLMResponse(
            content="hello", model="test", provider=ProviderType.GROQ,
            input_tokens=10, output_tokens=20, total_tokens=30,
            cost=0.001, latency_ms=100, finish_reason="stop",
        )
        assert r.content == "hello"
        assert r.total_tokens == 30
        assert r.cost == 0.001

    def test_timestamp_auto_set(self):
        r = LLMResponse(
            content="", model="t", provider=ProviderType.GROQ,
            input_tokens=0, output_tokens=0, total_tokens=0,
            cost=0.0, latency_ms=0, finish_reason="stop",
        )
        assert r.iso_timestamp is not None


class TestLLMError:
    def test_with_status_code(self):
        e = LLMError("API error", status_code=500, retryable=True)
        assert e.status_code == 500
        assert e.retryable is True
        assert "API error" in str(e)

    def test_without_status_code(self):
        e = LLMError("connection failed")
        assert e.status_code is None
        assert e.retryable is False


class TestLLMClientConfig:
    def test_provider_from_env(self):
        LLMClient._instance = None
        with patch.dict(os.environ, {
            "NEXUS_LLM_PROVIDER": "groq",
            "GROQ_API_KEY": "gsk_test",
        }, clear=True):
            client = LLMClient()
            assert client.provider == ProviderType.GROQ
            assert client._api_key == "gsk_test"

    def test_provider_from_arg(self):
        LLMClient._instance = None
        client = LLMClient(
            provider=ProviderType.ANTHROPIC,
            api_key="sk-test",
            default_model="claude-opus",
        )
        assert client.provider == ProviderType.ANTHROPIC
        assert client.default_model == "claude-opus"

    def test_default_model_per_provider_groq(self):
        LLMClient._instance = None
        with patch.dict(os.environ, {"GROQ_API_KEY": "gsk_test"}, clear=True):
            client = LLMClient(provider=ProviderType.GROQ)
            assert client.default_model == "llama-3.3-70b-versatile"

    def test_default_model_per_provider_xai(self):
        LLMClient._instance = None
        with patch.dict(os.environ, {"XAI_API_KEY": "xai_test"}, clear=True):
            client = LLMClient(provider=ProviderType.XAI)
            assert client.default_model == "grok-3"

    def test_default_model_per_provider_openai(self):
        LLMClient._instance = None
        with patch.dict(os.environ, {"OPENAI_API_KEY": "sk-test"}, clear=True):
            client = LLMClient(provider=ProviderType.OPENAI)
            assert client.default_model == "gpt-5-mini"

    def test_api_key_precedence(self):
        LLMClient._instance = None
        with patch.dict(os.environ, {
            "ANTHROPIC_API_KEY": "ant_key",
            "OPENAI_API_KEY": "oa_key",
            "GROQ_API_KEY": "gq_key",
        }, clear=True):
            client = LLMClient()
            assert client._api_key == "ant_key"

    def test_empty_api_key_doesnt_crash(self):
        LLMClient._instance = None
        with patch.dict(os.environ, {}, clear=True):
            client = LLMClient()
            assert client._api_key is None


class TestLLMClientSingleton:
    def test_singleton_returns_same_instance(self):
        LLMClient._instance = None
        c1 = LLMClient(provider=ProviderType.ANTHROPIC, api_key="key1")
        c2 = LLMClient(provider=ProviderType.GROQ, api_key="key2")
        assert c1 is c2

    def test_configure_updates_provider(self):
        LLMClient._instance = None
        client = LLMClient(provider=ProviderType.ANTHROPIC, api_key="test")
        client.configure(provider=ProviderType.GROQ, api_key="new_key")
        assert client.provider == ProviderType.GROQ

    def test_cost_tracking(self):
        LLMClient._instance = None
        client = LLMClient(provider=ProviderType.ANTHROPIC, api_key="test")
        assert client._total_cost == 0.0
        assert client._call_count == 0


class TestLLMClientPricing:
    def test_no_pricing_file_doesnt_crash(self):
        LLMClient._instance = None
        with patch("llm.client.PRICING_FILE", Path("/nonexistent/pricing.json")):
            client = LLMClient(provider=ProviderType.ANTHROPIC, api_key="test")
            assert client._pricing == {}

    def test_pricing_accessible_after_init(self):
        LLMClient._instance = None
        client = LLMClient(provider=ProviderType.GROQ, api_key="test")
        assert isinstance(client._pricing, dict)


class TestLLMClientConfigure:
    def test_reconfigure(self):
        LLMClient._instance = None
        client = LLMClient(provider=ProviderType.ANTHROPIC, api_key="old_key")
        client.configure(
            provider=ProviderType.GROQ,
            api_key="new_key",
            default_model="llama-3.3-70b",
        )
        assert client.provider == ProviderType.GROQ
        assert client.default_model == "llama-3.3-70b"

    def test_url_for_provider_groq(self):
        LLMClient._instance = None
        client = LLMClient(provider=ProviderType.GROQ, api_key="test")
        url = client._compat_base_urls.get(ProviderType.GROQ)
        assert url == "https://api.groq.com/openai/v1"
