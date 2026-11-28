"""Groq cloud text generation with public sources and local embeddings."""
import json
import os

import httpx

from backend.local_ai import OllamaProvider, validate_shape


def cloud_provider_name():
    return os.getenv("QUIZQUEST_CLOUD_PROVIDER", "openai").strip().lower()


def cloud_key_available():
    name = cloud_provider_name()
    key = {"groq": "GROQ_API_KEY", "openai": "OPENAI_API_KEY"}.get(name)
    return bool(key and os.getenv(key, "").strip())


class GroqProvider(OllamaProvider):
    def __init__(self):
        key = os.getenv("GROQ_API_KEY", "").strip()
        if not key:
            raise ValueError("Set GROQ_API_KEY in the backend .env using a Groq Free account.")
        super().__init__()
        self.local_client = self.client
        self.model = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
        self.validator_model = os.getenv("GROQ_VALIDATOR_MODEL", self.model)
        self.client = httpx.Client(base_url="https://api.groq.com/openai/v1", headers={"Authorization": "Bearer " + key}, timeout=httpx.Timeout(90, connect=10))

    def close(self):
        try:
            super().close()
        finally:
            self.local_client.close()

    def ensure_models(self):
        # Research/writing use Groq; only embeddings require a local model here.
        response = self.local_client.get("/api/tags", timeout=5)
        response.raise_for_status()
        installed = {row["name"] for row in response.json().get("models", [])}
        if self.embedding_name not in installed and self.embedding_name + ":latest" not in installed:
            raise ValueError("Download the local embedding model: ollama pull " + self.embedding_name)

    def embed(self, texts):
        # Use a separate client rather than ever sending embeddings/local URLs
        # through the credential-bearing cloud client.
        vectors = []
        for start in range(0, len(texts), 16):
            self.heartbeat()
            response = self.local_client.post("/api/embed", json={"model": self.embedding_name, "input": texts[start:start + 16], "truncate": False, "keep_alive": "20m"})
            response.raise_for_status()
            vectors.extend(response.json()["embeddings"])
        # Reuse the existing local vector validation without another request.
        from math import isfinite
        if len(vectors) != len(texts) or any(not vector or not any(vector) or not all(isinstance(v, (float, int)) and isfinite(v) for v in vector) for vector in vectors):
            raise ValueError("The local embedding model returned invalid vectors")
        return vectors

    def structured(self, instructions, payload, schema, model=None):
        self.heartbeat()
        response = self.client.post("/chat/completions", json={
            "model": model or self.model, "temperature": 0.15, "max_completion_tokens": 4096,
            "messages": [{"role": "system", "content": instructions + " Return only the requested JSON object."}, {"role": "user", "content": json.dumps(payload)}],
            "response_format": {"type": "json_schema", "json_schema": {"name": "quizquest", "strict": True, "schema": schema}},
        })
        response.raise_for_status()
        self.heartbeat()
        choices = response.json().get("choices", [])
        if not choices or choices[0].get("finish_reason") != "stop" or choices[0].get("message", {}).get("refusal"):
            raise ValueError("Cloud model did not finish a complete quiz response")
        result = json.loads(choices[0]["message"]["content"])
        validate_shape(result, schema)
        return result
