import asyncio

import httpx
import pytest
from pydantic import HttpUrl, ValidationError

from services.api_gateway.app.clients.health import probe
from services.api_gateway.app.core.config import Settings
from services.api_gateway.app.main import app


def test_startup_and_endpoints():
    async def check():
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                         base_url="http://gateway") as client:
                assert (await client.get("/")).json()["health"] == "/health"
                assert "swagger-ui" in (await client.get("/docs")).text
                assert "/health" in (await client.get("/openapi.json")).json()["paths"]
                headers = {"X-Request-ID": "test-01", "Origin": "http://localhost:8080"}
                response = await client.get("/health", headers=headers)
                assert response.status_code == 200
                assert response.json() == {"service": "API Gateway", "status": "up"}
                assert response.headers["X-Request-ID"] == "test-01"
                assert response.headers["Access-Control-Allow-Origin"] == headers["Origin"]
                missing = await client.get("/missing")
                assert missing.status_code == 404
                assert missing.json()["error"]["request_id"] == missing.headers["X-Request-ID"]

    asyncio.run(check())


def test_settings(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text("RETRIEVAL_SERVICE_URL=http://retrieval:8002\n", encoding="utf-8")
    monkeypatch.delenv("RETRIEVAL_SERVICE_URL", raising=False)
    monkeypatch.setenv("HEALTH_TIMEOUT_SECONDS", "1.25")
    settings = Settings(_env_file=env_file)
    assert settings.retrieval_service_url.host == "retrieval"
    assert settings.health_timeout_seconds == 1.25
    monkeypatch.setenv("HEALTH_TIMEOUT_SECONDS", "0")
    with pytest.raises(ValidationError):
        Settings(_env_file=env_file)


@pytest.mark.parametrize("scenario,expected", [
    ("healthy", "up"), ("refused", "down"), ("slow", "timeout"),
    ("wrong_service", "down"), ("invalid_json", "down"), ("unavailable", "down"),
])
def test_peer_probe_with_mock_transport(scenario, expected):
    async def mock_peer(request):
        assert request.url.path == "/health"
        assert request.headers["X-Request-ID"] == "test-probe"
        if scenario == "refused":
            raise httpx.ConnectError("Simulated connection refusal")
        if scenario == "slow":
            await asyncio.sleep(1)
        if scenario == "invalid_json":
            return httpx.Response(200, text="invalid")
        if scenario == "unavailable":
            return httpx.Response(503)
        name = "Other" if scenario == "wrong_service" else "Retrieval Service"
        return httpx.Response(200, json={"service": name, "status": "up"})

    async def run_probe():
        async with httpx.AsyncClient(transport=httpx.MockTransport(mock_peer)) as client:
            return await probe(client, "Retrieval Service", HttpUrl("http://retrieval:8002"),
                               0.1, "test-probe")

    assert asyncio.run(run_probe()) == {"service": "Retrieval Service", "status": expected}
