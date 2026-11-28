"""Explicit provider selection. Free mode never falls back to a paid API."""
import os

from backend.ai import OpenAIProvider
from backend.local_ai import OllamaProvider
from backend.hybrid_ai import HybridProvider


def provider_name():
    return os.getenv("QUIZQUEST_AI_PROVIDER", "ollama").strip().lower()


def provider_configured():
    return provider_name() in ("ollama", "hybrid") or (provider_name() == "openai" and bool(os.getenv("OPENAI_API_KEY")))


def setup_message():
    if provider_name() == "ollama":
        return "Start the free local Ollama server and download qwen3:4b and nomic-embed-text. Run scripts/start_free.ps1 for setup and launch. No paid API key is needed."
    if provider_name() == "openai":
        return "Set OPENAI_API_KEY on the backend, or select QUIZQUEST_AI_PROVIDER=ollama for free local AI."
    if provider_name() == "hybrid":
        return "Hybrid mode needs local Ollama. Run scripts/start_free.ps1 -Hybrid. For a free cloud account, set QUIZQUEST_CLOUD_PROVIDER=groq and GROQ_API_KEY in .env. Without the selected cloud key, generation stays local."
    return "Set QUIZQUEST_AI_PROVIDER to ollama (free local), hybrid (cloud with local fallback), or openai (paid API)."


def create_provider():
    name = provider_name()
    if name == "ollama":
        return OllamaProvider()
    if name == "openai":
        return OpenAIProvider()
    if name == "hybrid":
        return HybridProvider()
    raise ValueError(setup_message())
