from unittest.mock import Mock
import socket
from uuid import uuid4

from fastapi.testclient import TestClient
import httpx
import pytest
from pydantic import ValidationError
from qdrant_client.http.exceptions import ResponseHandlingException

from services.retrieval_service.app.core.config import Settings
from services.retrieval_service.app.main import create_app
from services.retrieval_service.app.services.encoder import Encoder


def body():
    return {"requester_id": str(uuid4()), "scope": "PERSONAL", "document_ids": [str(uuid4())], "question": "Cours ?"}


@pytest.fixture
def client():
    return TestClient(create_app(Settings()))


def test_health(client):
    assert client.get("/health").json() == {"service": "Retrieval Service", "status": "up"}


@pytest.mark.parametrize("changes", [{"question": "  "}, {"document_ids": []}, {"document_ids": None},
                                     {"requester_id": None}, {"scope": "ALL"}, {"owner_id": str(uuid4())},
                                     {"document_ids": ["invalide"]}, {"top_k": 100000}])
def test_invalid(client, changes):
    reply = client.post("/internal/v1/search", json=body() | changes, headers={"X-Request-ID": "test"})
    assert reply.status_code == 422 and reply.json()["error"]["request_id"] == "test"


def test_missing_and_duplicates(client):
    request = body()
    request["document_ids"] *= 2
    assert client.post("/internal/v1/search", json=request).status_code == 422
    del request["document_ids"]
    assert client.post("/internal/v1/search", json=request).status_code == 422


def test_top_k_cap():
    with pytest.raises(ValidationError):
        Settings(search_top_k=21)


def test_embedding_error(client, monkeypatch):
    broken = Mock()
    broken.encode.side_effect = RuntimeError("inference failed")
    monkeypatch.setattr("sentence_transformers.SentenceTransformer", lambda *a, **kw: broken)
    broken.max_seq_length = 128
    broken.get_sentence_embedding_dimension.return_value = 384
    assert client.post("/internal/v1/search", json=body()).status_code == 503


@pytest.mark.parametrize("fault,status", [(httpx.ReadTimeout("test"), 504), (httpx.ConnectError("test"), 503)])
def test_network_failure(client, monkeypatch, fault, status):
    monkeypatch.setattr(Encoder, "encode", lambda *args: [0.] * 384)
    monkeypatch.setattr("qdrant_client.QdrantClient.query_points", Mock(side_effect=ResponseHandlingException(fault)))
    assert client.post("/internal/v1/search", json=body()).status_code == status


def test_qdrant_offline(monkeypatch):
    with socket.socket() as reserved:
        reserved.bind(("127.0.0.1", 0))
        settings = Settings(qdrant_url=f"http://127.0.0.1:{reserved.getsockname()[1]}")
        client = TestClient(create_app(settings))
        monkeypatch.setattr(Encoder, "encode", lambda *args: [0.] * 384)
        assert client.post("/internal/v1/search", json=body()).status_code == 503
        assert client.get("/health").status_code == 200
