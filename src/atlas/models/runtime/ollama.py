from __future__ import annotations

import json
from urllib.error import HTTPError, URLError
from urllib.request import (
    Request, urlopen, build_opener,
    ProxyHandler, HTTPRedirectHandler,
)
from urllib.parse import urlsplit

from atlas.models.runtime.base import (
    GenerationResult,
    ModelRequest,
    ModelRuntime,
    ModelRuntimeError,
    RuntimeHealth,
)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise HTTPError(
            req.full_url, code, "Redirect denied", headers, fp
        )


class OllamaRuntime(ModelRuntime):
    """
    Adapter local para Ollama.

    Responsabilidades atuais:
    - verificar disponibilidade;
    - executar geração de texto;
    - receber contexto de sistema fornecido pelo Atlas.
    """

    def __init__(
        self,
        host: str = "http://127.0.0.1:11434",
        timeout_seconds: int = 120,
    ) -> None:
        self.host = host.rstrip("/")
        self.timeout_seconds = timeout_seconds

    @property
    def provider(self) -> str:
        return "ollama"

    def health(self) -> RuntimeHealth:
        url = f"{self.host}/api/tags"

        request = Request(
            url,
            method="GET",
            headers={
                "Accept": "application/json",
            },
        )

        try:
            with urlopen(
                request,
                timeout=self.timeout_seconds,
            ) as response:
                payload = response.read()

            data = json.loads(payload.decode("utf-8"))

            if not isinstance(data, dict):
                return RuntimeHealth(
                    available=False,
                    provider=self.provider,
                    detail="Resposta inesperada do runtime.",
                )

            models = data.get("models", [])

            return RuntimeHealth(
                available=True,
                provider=self.provider,
                detail=(
                    "Runtime Ollama disponível. "
                    f"Modelos detectados: {len(models)}."
                ),
            )

        except (HTTPError, URLError, TimeoutError, OSError) as exc:
            return RuntimeHealth(
                available=False,
                provider=self.provider,
                detail=f"Runtime Ollama indisponível: {exc}",
            )

        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            return RuntimeHealth(
                available=False,
                provider=self.provider,
                detail=f"Resposta inválida do runtime: {exc}",
            )

    def generate(
        self,
        model: str,
        prompt: str,
        *,
        system_prompt: str | None = None,
        timeout_seconds: float | None = None,
        local_only: bool = False,
    ) -> GenerationResult:
        if not model.strip():
            raise ModelRuntimeError(
                "Nome do modelo não pode estar vazio."
            )

        if not prompt.strip():
            raise ModelRuntimeError(
                "Prompt não pode estar vazio."
            )

        host = self.host
        open_request = urlopen

        if local_only:
            host = self.local_endpoint()

            if host is None:
                raise ModelRuntimeError("Local endpoint required")

            open_request = build_opener(
                ProxyHandler({}),
                NoRedirect(),
            ).open

        url = f"{host}/api/generate"

        request_body: dict[str, object] = {
            "model": model,
            "prompt": prompt,
            "stream": False,
        }

        if system_prompt:
            request_body["system"] = system_prompt

        body = json.dumps(
            request_body
        ).encode("utf-8")

        request = Request(
            url,
            data=body,
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
        )

        try:
            with open_request(
                request,
                timeout=(
                    min(self.timeout_seconds, timeout_seconds)
                    if timeout_seconds is not None
                    else self.timeout_seconds
                ),
            ) as response:
                payload = response.read()

            data = json.loads(payload.decode("utf-8"))

        except (HTTPError, URLError, TimeoutError, OSError) as exc:
            raise ModelRuntimeError(
                f"Falha ao executar o modelo '{model}': {exc}"
            ) from exc

        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ModelRuntimeError(
                f"Resposta inválida do runtime: {exc}"
            ) from exc

        if not isinstance(data, dict):
            raise ModelRuntimeError("Invalid runtime response")

        generated_text = data.get("response")

        if not isinstance(generated_text, str) or not generated_text.strip():
            raise ModelRuntimeError(
                "O runtime não retornou uma resposta textual válida."
            )

        return GenerationResult(
            model=model,
            response=generated_text.strip(),
            provider=self.provider,
            input_tokens=data.get("prompt_eval_count"),
            output_tokens=data.get("eval_count"),
        )

    def local_endpoint(self) -> str | None:
        try:
            parsed = urlsplit(self.host)
            port = parsed.port
        except ValueError:
            return None

        if (
            parsed.scheme != "http"
            or parsed.hostname not in {
                "localhost", "127.0.0.1", "::1"
            }
            or parsed.username is not None
            or parsed.password is not None
            or parsed.path not in {"", "/"}
            or parsed.query
            or parsed.fragment
        ):
            return None

        host = (
            "[::1]" if parsed.hostname == "::1"
            else "127.0.0.1"
        )

        return f"http://{host}" + (
            f":{port}" if port is not None else ""
        )

    @property
    def is_local(self) -> bool:
        return self.local_endpoint() is not None

    def _local_model_names(self, path: str) -> list[str]:
        if path not in {"/api/tags", "/api/ps"}:
            raise ModelRuntimeError("Invalid model status endpoint")

        host = self.local_endpoint()

        if host is None:
            raise ModelRuntimeError("Local endpoint required")

        opener = build_opener(
            ProxyHandler({}),
            NoRedirect(),
        )

        request = Request(
            host + path,
            method="GET",
            headers={"Accept": "application/json"},
        )

        try:
            with opener.open(request, timeout=5) as response:
                payload = response.read(2_000_001)

            if len(payload) > 2_000_000:
                raise ModelRuntimeError("Model status payload too large")

            data = json.loads(payload)

            if not isinstance(data, dict):
                raise ModelRuntimeError("Invalid model status")

            models = data.get("models")

            if not isinstance(models, list):
                raise ModelRuntimeError("Invalid model inventory")

            names = []

            for item in models:
                if not isinstance(item, dict):
                    raise ModelRuntimeError("Invalid model entry")

                name = item.get("name") or item.get("model")

                if not isinstance(name, str) or not name.strip():
                    raise ModelRuntimeError("Invalid model name")

                names.append(name)

            return sorted(set(names))

        except (
            HTTPError,
            URLError,
            TimeoutError,
            OSError,
            UnicodeError,
            json.JSONDecodeError,
        ) as exc:
            raise ModelRuntimeError("Model status unavailable") from exc

    def local_model_status(self) -> dict:
        status = {
            "provider": self.provider,
            "online": False,
            "installed_models": [],
            "running_models": [],
            "running_verified": False,
        }

        try:
            status["installed_models"] = self._local_model_names("/api/tags")
        except ModelRuntimeError:
            return status

        status["online"] = True

        try:
            status["running_models"] = self._local_model_names("/api/ps")
            status["running_verified"] = True
        except ModelRuntimeError:
            pass

        return status

    def generate_request(
        self,
        model: str,
        request: ModelRequest,
    ) -> GenerationResult:
        private = request.privacy != "external_allowed"

        return self.generate(
            model=model,
            prompt=request.prompt,
            system_prompt=request.system_prompt,
            timeout_seconds=request.timeout_seconds,
            local_only=private or self.is_local,
        )
