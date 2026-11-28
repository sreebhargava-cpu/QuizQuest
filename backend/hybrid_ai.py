"""Explicit cloud-first batches with local embeddings and a local fallback."""
import httpx

from backend.ai import OpenAIProvider
from backend.local_ai import OllamaProvider
from backend.groq_ai import GroqProvider, cloud_provider_name, cloud_key_available


class CloudUnavailable(RuntimeError):
    """Transport/API failure; restart research locally, without relaxing checks."""


class HybridProvider:
    def __init__(self):
        self.local = OllamaProvider()
        name = cloud_provider_name()
        if name not in ("openai", "groq"):
            self.local.close()
            raise ValueError("Set QUIZQUEST_CLOUD_PROVIDER to groq or openai.")
        self.cloud = (GroqProvider() if name == "groq" else OpenAIProvider()) if cloud_key_available() else None
        self.cloud_enabled = self.cloud is not None
        # Always use one vector space, including when a batch falls back halfway.
        self.embedding_model = self.local.embedding_model
        self.heartbeat = lambda: None

    def close(self):
        try:
            if self.cloud:
                self.cloud.close()
        finally:
            self.local.close()

    def _call(self, method, *args):
        provider = self.cloud if self.cloud_enabled else self.local
        provider.heartbeat = self.heartbeat
        try:
            return getattr(provider, method)(*args)
        except httpx.HTTPError as exc:
            if self.cloud_enabled:
                # Do not expose an API response, credentials, or request details.
                raise CloudUnavailable("Cloud AI is unavailable; retry this batch with local AI.") from exc
            raise

    def discover(self, *args):
        return self._call("discover", *args)

    def generate(self, facts):
        return self._call("generate", facts)

    def check(self, candidate, fact):
        return self._call("check", candidate, fact)

    def same_concept(self, candidate, neighbours):
        return self._call("same_concept", candidate, neighbours)

    def embed(self, texts):
        self.local.heartbeat = self.heartbeat
        return self.local.embed(texts)
