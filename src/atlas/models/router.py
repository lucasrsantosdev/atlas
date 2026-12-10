from __future__ import annotations

import logging
import json
import math
import time
from dataclasses import dataclass, replace

from atlas.models.runtime import (
    GenerationResult,
    ModelRequest,
    OllamaRuntime,
    ModelRuntime,
    ModelRuntimeError,
)


logger = logging.getLogger("atlas.models.router")


class ModelRouterError(RuntimeError):
    """Erro de roteamento de modelos do Atlas."""


@dataclass(frozen=True)
class ModelRoute:
    role: str
    model_name: str
    runtime: ModelRuntime
    capabilities: frozenset[str] = frozenset({"reasoning"})
    priority: int = 100
    local: bool = False


@dataclass(frozen=True)
class RouterStatus:
    ready: bool
    registered_routes: int
    available_roles: tuple[str, ...]
    detail: str


class ModelRouter:
    """
    Model Router mínimo do Atlas.
    """

    def __init__(
        self,
        retries: int = 1,
        circuit_failures: int = 3,
        circuit_cooldown: float = 30.0,
        clock=None,
    ) -> None:
        if type(retries) is not int or not 0 <= retries <= 3:
            raise ValueError("Invalid retry count")

        if type(circuit_failures) is not int or circuit_failures < 1:
            raise ValueError("Invalid circuit threshold")

        if not math.isfinite(circuit_cooldown) or circuit_cooldown <= 0:
            raise ValueError("Invalid circuit cooldown")

        self._routes: dict[str, ModelRoute] = {}
        self.retries = retries
        self.circuit_failures = circuit_failures
        self.circuit_cooldown = circuit_cooldown
        self._clock = clock if clock is not None else time.monotonic
        self._failures = {}
        self._opened = {}

    def register(
        self,
        *,
        role: str,
        model_name: str,
        runtime: ModelRuntime,
        capabilities=None,
        priority: int = 100,
        local: bool | None = None,
    ) -> None:
        normalized_role = role.strip().lower()
        normalized_model = model_name.strip()

        if not normalized_role:
            raise ModelRouterError(
                "A função do modelo não pode estar vazia."
            )

        if not normalized_model:
            raise ModelRouterError(
                "O nome do modelo não pode estar vazio."
            )

        if local is not None and type(local) is not bool:
            raise ModelRouterError("Invalid local flag")

        if type(priority) is not int:
            raise ModelRouterError("Invalid route priority")

        if local is None:
            local = isinstance(runtime, OllamaRuntime) and runtime.is_local

        if local and isinstance(runtime, OllamaRuntime) and not runtime.is_local:
            raise ModelRouterError("Remote Ollama cannot be a local route")

        if isinstance(capabilities, str):
            raise ModelRouterError("Capabilities must be a collection")

        caps = frozenset(
            {"reasoning"} if capabilities is None else capabilities
        )

        if not caps or not all(
            isinstance(c, str) and c.strip() for c in caps
        ):
            raise ModelRouterError("Invalid capabilities")

        self._failures.pop(normalized_role, None)
        self._opened.pop(normalized_role, None)

        self._routes[normalized_role] = ModelRoute(
            role=normalized_role,
            model_name=normalized_model,
            runtime=runtime,
            capabilities=caps,
            priority=priority,
            local=local,
        )

        logger.info(
            "Rota registrada: role=%s model=%s provider=%s",
            normalized_role,
            normalized_model,
            runtime.provider,
        )

    def get_route(self, role: str) -> ModelRoute:
        normalized_role = role.strip().lower()

        route = self._routes.get(normalized_role)

        if route is None:
            logger.warning(
                "Rota inexistente solicitada: role=%s",
                normalized_role,
            )

            raise ModelRouterError(
                f"Nenhum modelo registrado para a função '{normalized_role}'."
            )

        return route

    def available_roles(self) -> tuple[str, ...]:
        return tuple(self._routes.keys())

    def status(self) -> RouterStatus:
        if not self._routes:
            return RouterStatus(
                ready=False,
                registered_routes=0,
                available_roles=(),
                detail="Nenhuma rota de modelo registrada.",
            )

        unavailable_roles: list[str] = []

        for role, route in self._routes.items():
            health = route.runtime.health()

            if not health.available:
                unavailable_roles.append(role)

        if unavailable_roles:
            return RouterStatus(
                ready=False,
                registered_routes=len(self._routes),
                available_roles=self.available_roles(),
                detail=(
                    "Runtimes indisponíveis para: "
                    + ", ".join(unavailable_roles)
                ),
            )

        return RouterStatus(
            ready=True,
            registered_routes=len(self._routes),
            available_roles=self.available_roles(),
            detail=(
                f"Model Router ativo com "
                f"{len(self._routes)} rota(s)."
            ),
        )

    def generate(
        self,
        prompt: str,
        *,
        role: str = "primary",
        system_prompt: str | None = None,
    ) -> GenerationResult:
        route = self.get_route(role)

        health = route.runtime.health()

        if not health.available:
            logger.error(
                "Runtime indisponível: role=%s model=%s",
                route.role,
                route.model_name,
            )

            raise ModelRuntimeError(
                f"Runtime da função '{route.role}' está indisponível."
            )

        logger.info(
            "Iniciando geração: role=%s model=%s",
            route.role,
            route.model_name,
        )

        started_at = time.perf_counter()

        result = route.runtime.generate(
            model=route.model_name,
            prompt=prompt,
            system_prompt=system_prompt,
        )

        elapsed_seconds = time.perf_counter() - started_at

        logger.info(
            "Geração concluída: role=%s model=%s duration=%.2fs",
            route.role,
            route.model_name,
            elapsed_seconds,
        )

        return result

    def generate_request(
        self,
        request: ModelRequest,
    ) -> GenerationResult:
        if not isinstance(request, ModelRequest):
            raise TypeError("ModelRequest required")

        if not isinstance(request.prompt, str) or not request.prompt.strip():
            raise ValueError("Prompt must not be empty")

        if request.privacy not in {
            "local_only", "local_preferred", "external_allowed"
        }:
            raise ValueError("Invalid privacy mode")

        if (
            isinstance(request.timeout_seconds, bool)
            or not isinstance(request.timeout_seconds, (int, float))
            or not math.isfinite(request.timeout_seconds)
            or request.timeout_seconds <= 0
        ):
            raise ValueError("Invalid request timeout")

        if (
            not isinstance(request.capabilities, frozenset)
            or not request.capabilities
            or not all(isinstance(c, str) and c for c in request.capabilities)
        ):
            raise ValueError("Invalid requested capabilities")

        preferred = None

        if request.preferred_role is not None:
            preferred = self.get_route(request.preferred_role).role

        routes = [
            route for route in self._routes.values()
            if request.capabilities <= route.capabilities
            and (
                route.local
                or request.privacy == "external_allowed"
            )
        ]

        routes.sort(key=lambda route: (
            route.role != preferred,
            not route.local,
            route.priority,
            route.role,
        ))

        deadline = self._clock() + request.timeout_seconds

        for route in routes:

            for _ in range(self.retries + 1):

                remaining = deadline - self._clock()

                if remaining <= 0:
                    raise ModelRuntimeError("Request budget exhausted")

                if self._clock() < self._opened.get(route.role, 0):
                    break

                attempt = replace(
                    request,
                    timeout_seconds=remaining,
                )

                try:
                    result = route.runtime.generate_request(
                        route.model_name,
                        attempt,
                    )

                    if not isinstance(result, GenerationResult):
                        raise ModelRuntimeError("Invalid generation result")

                    if not isinstance(result.response, str) or not result.response.strip():
                        raise ModelRuntimeError("Empty generation result")

                    if request.structured:
                        json.loads(result.response)

                except (ModelRuntimeError, TimeoutError, OSError, json.JSONDecodeError):

                    failures = self._failures.get(route.role, 0) + 1
                    self._failures[route.role] = failures

                    if failures >= self.circuit_failures:
                        self._opened[route.role] = (
                            self._clock() + self.circuit_cooldown
                        )
                        break

                    continue

                if self._clock() >= deadline:
                    raise ModelRuntimeError("Request budget exhausted")

                self._failures[route.role] = 0
                self._opened.pop(route.role, None)

                return result

        raise ModelRuntimeError("No eligible model route succeeded")
