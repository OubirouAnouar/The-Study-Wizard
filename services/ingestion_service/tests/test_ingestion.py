from unittest.mock import Mock
from uuid import uuid4
import socket

from fastapi.testclient import TestClient
import httpx
import pytest
from qdrant_client.http.exceptions import ResponseHandlingException

from services.ingestion_service.app.core.config import Settings
from services.ingestion_service.app.core.errors import IngestionError
from services.ingestion_service.app.main import create_app
from services.ingestion_service.app.processors.embeddings import Encoder
from services.ingestion_service.app.processors.pdf import pages
from services.ingestion_service.app.repositories.vectors import qdrant_errors


def test_page_provenance(pdf):
    assert pages(pdf("Premier cours.", "", "Troisieme   page.")) == [(1, "Premier cours."), (3, "Troisieme page.")]


@pytest.mark.parametrize("reason", ["INVALID_PDF", "PDF_NO_TEXT"])
def test_invalid_upload(reason, tmp_path, pdf):
    client = TestClient(create_app(Settings(ingestion_state_dir=tmp_path)))
    result = client.post("/internal/v1/index", data={"document_id": str(uuid4()), "owner_id": str(uuid4()),
                         "visibility": "PERSONAL"}, headers={"X-Request-ID": "demo"},
                         files={"file": ("demo.pdf", pdf("") if reason == "PDF_NO_TEXT" else b"%PDF-bad",
                                         "application/pdf")})
    assert result.status_code == 422
    assert result.json()["error"]["code"] == reason
    assert result.json()["error"]["request_id"] == "demo"


def test_embedding_failure():
    encoder = Encoder(Settings())
    encoder.model = Mock()
    encoder.model.encode.side_effect = RuntimeError("inference failed")
    with pytest.raises(IngestionError, match="embeddings") as error:
        encoder.encode(["cours"])
    assert error.value.status == 503


def test_qdrant_timeout():
    with pytest.raises(IngestionError) as error:
        with qdrant_errors():
            raise ResponseHandlingException(httpx.ReadTimeout("test"))
    assert error.value.status == 504


def test_purge_offline_is_durable(tmp_path, pdf):
    did = str(uuid4())
    with socket.socket() as reserved:
        reserved.bind(("127.0.0.1", 0))
        settings = Settings(ingestion_state_dir=tmp_path,
                            qdrant_url=f"http://127.0.0.1:{reserved.getsockname()[1]}")
        client = TestClient(create_app(settings))
        assert client.get("/health").json()["status"] == "up"
        assert client.delete(f"/internal/v1/documents/{did}/chunks").status_code == 503
        restarted = TestClient(create_app(settings))
        result = restarted.post("/internal/v1/index", data={"document_id": did, "owner_id": str(uuid4()),
                                "visibility": "PERSONAL"}, files={"file": ("demo.pdf", pdf("cours"), "application/pdf")})
        assert result.status_code == 409
