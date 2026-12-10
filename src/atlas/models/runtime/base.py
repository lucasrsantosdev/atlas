from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


class ModelRuntimeError(RuntimeError):
    """Erro durante a execução de um runtime de modelo."""


@dataclass(frozen=True)
class RuntimeHealth:
    available: bool
    provider: str
    detail: str


@dataclass(frozen=True)
class GenerationResult:
    model: str
    response: str
    provider: str = "unknown"
    input_tokens: int | None = None
    output_tokens: int | None = None


@dataclass(frozen=True)
class ModelRequest:
    prompt: str
    capabilities: frozenset[str] = frozenset({"reasoning"})
    system_prompt: str | None = None
    preferred_role: str | None = None
    privacy: str = "local_only"
    timeout_seconds: float = 60.0
    structured: bool = False


class ModelRuntime(ABC):
    """
    Contrato comum para runtimes cognitivos do Atlas.

    O Atlas Core não depende diretamente de Ollama,
    llama.cpp ou qualquer outro runtime específico.
    """

    @property
    @abstractmethod
    def provider(self) -> str:
        raise NotImplementedError

    @abstractmethod
    def health(self) -> RuntimeHealth:
        raise NotImplementedError

    @abstractmethod
    def generate(
        self,
        model: str,
        prompt: str,
        *,
        system_prompt: str | None = None,
    ) -> GenerationResult:
        raise NotImplementedError

    def generate_request(
        self,
        model: str,
        request: ModelRequest,
    ) -> GenerationResult:
        """Compatibility adapter for existing runtimes."""
        return self.generate(
            model=model,
            prompt=request.prompt,
            system_prompt=request.system_prompt,
        )
