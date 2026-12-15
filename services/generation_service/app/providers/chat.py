import asyncio

import httpx

from ..core.errors import GenerationError, invalid_output


class ChatProvider:
    def __init__(self, settings, transport=None):
        self.settings = settings
        self.transport = transport

    async def complete(self, messages):
        settings = self.settings
        key = settings.llm_api_key.get_secret_value().strip() if settings.llm_api_key else ""
        if not key:
            raise GenerationError(503, "LLM_NOT_CONFIGURED", "Clé du fournisseur non configurée.")
        payload = {"model": settings.llm_model, "messages": messages, "temperature": settings.llm_temperature,
                   "max_completion_tokens": settings.llm_max_tokens, "response_format": {"type": "json_object"}}
        url = str(settings.llm_base_url).rstrip("/") + "/chat/completions"
        try:
            async with asyncio.timeout(settings.llm_timeout):
                async with httpx.AsyncClient(timeout=settings.llm_timeout, transport=self.transport,
                                             trust_env=False) as client:
                    response = await client.post(url, json=payload, headers={"Authorization": "Bearer " + key})
        except (TimeoutError, httpx.TimeoutException):
            raise GenerationError(504, "LLM_TIMEOUT", "Délai du fournisseur dépassé.") from None
        except httpx.RequestError:
            raise GenerationError(503, "LLM_UNAVAILABLE", "Fournisseur inaccessible.") from None
        if response.status_code in (401, 403):
            raise GenerationError(503, "LLM_ACCESS_DENIED", "Accès au fournisseur refusé.")
        if response.status_code == 429:
            raise GenerationError(503, "LLM_RATE_LIMIT", "Limite du fournisseur atteinte.")
        if response.status_code in (408, 504):
            raise GenerationError(504, "LLM_TIMEOUT", "Délai du fournisseur dépassé.")
        if response.status_code >= 500:
            raise GenerationError(503, "LLM_UNAVAILABLE", "Fournisseur indisponible.")
        if response.status_code != 200:
            raise invalid_output()
        try:
            choice = response.json()["choices"][0]
            content = choice["message"]["content"]
            if choice["finish_reason"] != "stop" or not isinstance(content, str):
                raise ValueError
            return content
        except (KeyError, IndexError, ValueError, TypeError):
            raise invalid_output() from None
