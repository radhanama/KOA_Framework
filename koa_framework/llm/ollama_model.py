"""Ollama providers — drop-in replacements for Gemini LLM and SentenceTransformer.

Uses Ollama HTTP API (llama.cpp backend) which runs on GPU and supports
older CUDA architectures (e.g., GTX 980 Ti / sm_52).

Provides:
  - OllamaModel     → drop-in for genai.GenerativeModel
  - OllamaEmbedder  → drop-in for sentence_transformers.SentenceTransformer

Interface contracts:
    model.generate_content(prompt) → response.text
    embedder.encode(texts) → np.ndarray

Usage:
    from koa_framework.llm.ollama_model import OllamaModel, OllamaEmbedder

    model = OllamaModel("qwen2.5:3b")
    resp = model.generate_content("Translate to Prolog: ...")
    print(resp.text)

    embedder = OllamaEmbedder("nomic-embed-text")
    vectors = embedder.encode(["text1", "text2"])  # shape: (2, 768)
"""

import logging
from dataclasses import dataclass
from typing import List, Union

import numpy as np
import requests

logger = logging.getLogger(__name__)

DEFAULT_OLLAMA_URL = "http://localhost:11434"


# ═══════════════════════════════════════════════════════════════════════════
#  LLM — drop-in replacement for genai.GenerativeModel
# ═══════════════════════════════════════════════════════════════════════════

@dataclass
class OllamaResponse:
    """Mimics genai.types.GenerateContentResponse so .text works."""
    text: str


class OllamaModel:
    """Drop-in replacement for google.generativeai.GenerativeModel.

    Implements generate_content(prompt) → response.text,
    which is all the KOA pipeline jobs need.
    """

    def __init__(
        self,
        model_name: str = "qwen2.5:3b",
        base_url: str = DEFAULT_OLLAMA_URL,
        temperature: float = 0.3,
        num_ctx: int = 8192,
        timeout: int = 300,
    ):
        self.model_name = model_name
        self.base_url = base_url.rstrip("/")
        self.temperature = temperature
        self.num_ctx = num_ctx
        self.timeout = timeout
        self._verify_connection()

    def _verify_connection(self):
        """Check that Ollama is running and the model is available."""
        try:
            r = requests.get(f"{self.base_url}/api/tags", timeout=5)
            r.raise_for_status()
            models = [m["name"] for m in r.json().get("models", [])]
            base = self.model_name.split(":")[0]
            available = [m for m in models if m.startswith(base)]
            if not available:
                logger.warning(
                    f"Model '{self.model_name}' not found in Ollama. "
                    f"Available: {models}. Will attempt to pull on first use."
                )
            else:
                logger.info(f"✅ Ollama model ready: {self.model_name}")
        except requests.ConnectionError:
            raise RuntimeError(
                f"Cannot connect to Ollama at {self.base_url}. "
                "Start it with: ollama serve"
            )

    def generate_content(self, prompt: str, **kwargs) -> OllamaResponse:
        """Generate text — same interface as genai.GenerativeModel.generate_content().

        Accepts **kwargs for compatibility with Gemini-specific parameters
        (generation_config, safety_settings, request_options, etc.)
        which are silently ignored — except for ``response_format`` which
        is translated to Ollama's ``format`` parameter.

        Use ``response_format="json"`` to force valid JSON output.
        """
        payload = {
            "model": self.model_name,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": self.temperature,
                "num_ctx": self.num_ctx,
            },
        }

        # Support JSON mode via response_format kwarg or explicit format
        fmt = kwargs.get("response_format") or kwargs.get("format")
        if fmt == "json":
            payload["format"] = "json"

        r = requests.post(
            f"{self.base_url}/api/generate",
            json=payload,
            timeout=self.timeout,
        )
        r.raise_for_status()
        data = r.json()

        text = data.get("response", "").strip()
        if not text:
            raise RuntimeError(f"Empty response from Ollama ({self.model_name})")

        tokens = data.get("eval_count", 0)
        duration_ms = data.get("total_duration", 0) / 1_000_000
        logger.debug(f"Ollama: {tokens} tokens in {duration_ms:.0f}ms")

        return OllamaResponse(text=text)

    def __repr__(self):
        return f"OllamaModel({self.model_name!r})"


# ═══════════════════════════════════════════════════════════════════════════
#  EMBEDDINGS — drop-in replacement for SentenceTransformer
# ═══════════════════════════════════════════════════════════════════════════

class OllamaEmbedder:
    """Drop-in replacement for sentence_transformers.SentenceTransformer.

    Uses Ollama's /api/embed endpoint which runs on GPU via llama.cpp.
    Compatible with GTX 980 Ti (sm_52) since it doesn't use PyTorch CUDA.

    Implements:
        .encode(texts) → np.ndarray      (batch)
        .encode(text)  → np.ndarray       (single)
    """

    def __init__(
        self,
        model_name: str = "nomic-embed-text",
        base_url: str = DEFAULT_OLLAMA_URL,
        batch_size: int = 64,
        timeout: int = 120,
    ):
        self.model_name = model_name
        self.base_url = base_url.rstrip("/")
        self.batch_size = batch_size
        self.timeout = timeout
        self._dimensions = None
        self._verify()

    def _verify(self):
        """Verify model is available and detect embedding dimensions."""
        try:
            r = requests.post(
                f"{self.base_url}/api/embed",
                json={"model": self.model_name, "input": "test"},
                timeout=30,
            )
            r.raise_for_status()
            emb = r.json().get("embeddings", [[]])
            if emb and emb[0]:
                self._dimensions = len(emb[0])
                logger.info(
                    f"✅ Ollama embedder ready: {self.model_name} "
                    f"(dim={self._dimensions}, GPU)"
                )
            else:
                raise RuntimeError(f"Empty embedding from {self.model_name}")
        except requests.ConnectionError:
            raise RuntimeError(
                f"Cannot connect to Ollama at {self.base_url}. "
                "Start it with: ollama serve"
            )

    @property
    def dimensions(self) -> int:
        """Embedding dimensionality."""
        if self._dimensions is None:
            self._verify()
        return self._dimensions

    def encode(
        self,
        sentences: Union[str, List[str]],
        show_progress_bar: bool = False,
        batch_size: int = None,
        **kwargs,
    ) -> np.ndarray:
        """Encode texts into embeddings — same interface as SentenceTransformer.encode().

        Args:
            sentences: Single string or list of strings
            show_progress_bar: Ignored (compatibility)
            batch_size: Override default batch size
            **kwargs: Ignored (compatibility)

        Returns:
            np.ndarray of shape (n, dim) for list input, (dim,) for single string
        """
        single_input = isinstance(sentences, str)
        if single_input:
            sentences = [sentences]

        effective_batch = batch_size or self.batch_size
        all_embeddings = []

        for i in range(0, len(sentences), effective_batch):
            batch = sentences[i : i + effective_batch]
            r = requests.post(
                f"{self.base_url}/api/embed",
                json={"model": self.model_name, "input": batch},
                timeout=self.timeout,
            )
            r.raise_for_status()
            embeddings = r.json().get("embeddings", [])

            if len(embeddings) != len(batch):
                raise RuntimeError(
                    f"Expected {len(batch)} embeddings, got {len(embeddings)}"
                )
            all_embeddings.extend(embeddings)

        result = np.array(all_embeddings, dtype=np.float32)
        return result[0] if single_input else result
