"""Vérification active des pairs, accessible aussi en ligne de commande."""

import asyncio
import json
from uuid import uuid4

import httpx
from pydantic import HttpUrl

from ..core.config import Settings


async def probe(client: httpx.AsyncClient, name: str, url: HttpUrl,
                timeout: float, request_id: str) -> dict[str, str]:
    status = "down"
    try:
        async with asyncio.timeout(timeout):
            response = await client.get(
                f"{str(url).rstrip('/')}/health",
                headers={"X-Request-ID": request_id},
                timeout=timeout,
            )
            if response.status_code == 200:
                body = response.json()
                if isinstance(body, dict) and body.get("service") == name and body.get("status") == "up":
                    status = "up"
    except (httpx.TimeoutException, TimeoutError):
        status = "timeout"
    except (httpx.RequestError, ValueError):
        pass
    return {"service": name, "status": status}


async def check_remote_services(settings: Settings, request_id: str) -> list[dict[str, str]]:
    async with httpx.AsyncClient(trust_env=False) as client:
        return await asyncio.gather(*(
            probe(client, name, url, settings.health_timeout_seconds, request_id)
            for name, url in settings.remote_services.items()
        ))


if __name__ == "__main__":
    results = asyncio.run(check_remote_services(Settings(), str(uuid4())))
    print(json.dumps(results, indent=2))
    raise SystemExit(0 if all(item["status"] == "up" for item in results) else 1)
