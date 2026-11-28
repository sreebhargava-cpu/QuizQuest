"""Explicit provider selection. Free mode never falls back to a paid API."""
import os

from backend.ai import OpenAIProvider
from backend.local_ai import OllamaProvider


def provider_name():
    return os.getenv("QUIZQUEST_AI_PROVIDER", "ollama").strip().lower()


def provider_configured():
    return provider_name() == "ollama" or (provider_name() == "openai" and bool(os.getenv("OPENAI_API_KEY")))


def setup_message():
    if provider_name() == "ollama":
        return "Start the free local Ollama server and download qwen3:4b and nomic-embed-text. Run scripts/start_free.ps1 for setup and launch. No paid API key is needed."
    if provider_name() == "openai":
        return "Set OPENAI_API_KEY on the backend, or select QUIZQUEST_AI_PROVIDER=ollama for free local AI."
    return "Set QUIZQUEST_AI_PROVIDER to ollama (free local) or openai (optional paid API)."


def create_provider():
    name = provider_name()
    if name == "ollama":
        return OllamaProvider()
    if name == "openai":
        return OpenAIProvider()
    raise ValueError(setup_message())
