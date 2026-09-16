from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from cac.secrets import env_availability


@dataclass
class GenerationResult:
    text: str
    input_tokens: int | None
    output_tokens: int | None
    latency_s: float | None
    time_to_first_token_s: float | None
    backend: str
    model_id: str
    model_revision: str | None
    quantization: str | None
    error: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


class ModelBackend(ABC):
    backend_id: str

    @abstractmethod
    def load(self) -> None:
        raise NotImplementedError

    @abstractmethod
    def generate(self, messages: list[dict[str, str]], max_tokens: int, temperature: float) -> GenerationResult:
        raise NotImplementedError


class DummyBackend(ModelBackend):
    backend_id = "dummy"

    def __init__(self, response: str = "The correct answer is A: placeholder"):
        self.response = response
        self.loaded = False

    def load(self) -> None:
        self.loaded = True

    def generate(self, messages: list[dict[str, str]], max_tokens: int, temperature: float) -> GenerationResult:
        if not self.loaded:
            self.load()
        return GenerationResult(
            text=self.response,
            input_tokens=sum(len(m["content"].split()) for m in messages),
            output_tokens=len(self.response.split()),
            latency_s=0.0,
            time_to_first_token_s=0.0,
            backend=self.backend_id,
            model_id="dummy",
            model_revision=None,
            quantization=None,
            metadata={"max_tokens": max_tokens, "temperature": temperature},
        )


class MLXBackend(ModelBackend):
    backend_id = "mlx_local"

    def __init__(self, repo: str, revision: str, quantization: str, allow_inference: bool = False):
        self.repo = repo
        self.revision = revision
        self.quantization = quantization
        self.allow_inference = allow_inference
        self.model = None
        self.tokenizer = None

    def load(self) -> None:
        if not self.allow_inference:
            raise RuntimeError("MLX load is disabled until an approved local experiment.")
        from cac.model_policy import assert_weight_load_allowed

        assert_weight_load_allowed(self.repo, self.revision, self.quantization)
        from cac.mlx_infer import load_mlx

        self.model, self.tokenizer = load_mlx(self.repo, self.revision)

    def generate(self, messages, max_tokens, temperature) -> GenerationResult:
        raise RuntimeError("Use cac.mlx_infer.generate_one for approved local experiments.")


class GroqNotApprovedError(RuntimeError):
    pass


class GroqBackend(ModelBackend):
    backend_id = "groq"

    def __init__(self, model_id: str, approved: bool = False):
        self.model_id = model_id
        self.approved = approved

    def load(self) -> None:
        available = env_availability(("GROQ_API_KEY",))["GROQ_API_KEY"]
        if not self.approved:
            raise GroqNotApprovedError("Groq is optional and not approved for this run.")
        from cac.model_policy import assert_weight_load_allowed

        assert_weight_load_allowed(self.model_id, "groq")
        if not available:
            raise GroqNotApprovedError("GROQ_API_KEY is not available in the environment.")
        raise GroqNotApprovedError("Groq generate is disabled; no API call is made.")

    def generate(self, messages, max_tokens, temperature) -> GenerationResult:
        raise GroqNotApprovedError("Groq generate is disabled; no API call is made.")
