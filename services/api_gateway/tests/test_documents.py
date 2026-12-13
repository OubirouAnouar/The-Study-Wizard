import asyncio
from email import policy
from email.parser import BytesParser
from io import BytesIO
import secrets
import socket
from uuid import UUID, uuid4

import httpx
import pytest
from pypdf import PdfWriter
from sqlalchemy import select

from services.api_gateway.app.clients.ingestion import IngestionClient, ingestion_client
from services.api_gateway.app.core.config import Settings
from services.api_gateway.app.core.database import database_engine, transaction
from services.api_gateway.app.core.security import auth_settings, issue_token
from services.api_gateway.app.main import app
from services.api_gateway.app.models.entities import Document, User


@pytest.fixture
def pdf():
    out = BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=300)
    writer.write(out)
    return out.getvalue()


class MockIngestion:
    mode = "confirm"

    def __init__(self):
        self.indexed = []
        self.purged = []
        self.on_index = None

    def __call__(self, request):
        if self.mode == "timeout":
            raise httpx.ReadTimeout("test")
        if request.method == "DELETE":
            self.purged.append(request.url.path)
            return httpx.Response(503 if self.mode == "down" else 204)
        assert request.url.path == "/internal/v1/index"
        raw = b"Content-Type: " + request.headers["Content-Type"].encode() + b"\r\n\r\n" + request.content
        parts = BytesParser(policy=policy.default).parsebytes(raw).iter_parts()
        fields = {part.get_param("name", header="content-disposition"): part.get_payload(decode=True)
                  for part in parts}
        assert set(fields) == {"file", "document_id", "owner_id", "visibility"}
        self.indexed.append(fields)
        if self.on_index:
            self.on_index(UUID(fields["document_id"].decode()))
        confirmed = fields["document_id"].decode() if self.mode == "confirm" else str(uuid4())
        return httpx.Response(200, json={"document_id": confirmed, "chunk_count": 2})


@pytest.fixture
def gateway(db, tmp_path, monkeypatch):
    with socket.socket() as reserved:
        reserved.bind(("127.0.0.1", 0))
        settings = Settings(upload_dir=tmp_path, pdf_max_bytes=2048, jwt_secret=secrets.token_urlsafe(48),
                            ingestion_service_url=f"http://127.0.0.1:{reserved.getsockname()[1]}")
        mock = MockIngestion()
        def ingestion():
            transport = None if mock.mode == "offline" else httpx.MockTransport(mock)
            return IngestionClient(settings, transport)

        for dep, value in [(auth_settings, lambda: settings), (database_engine, lambda: db),
                           (ingestion_client, ingestion)]:
            monkeypatch.setitem(app.dependency_overrides, dep, value)
        headers = {}
        with transaction(db) as session:
            for name in ["ADMIN", "Alice", "Bob"]:
                user = User(role="ADMIN" if name == "ADMIN" else "STUDENT",
                            email=f"{uuid4()}@example.test", password_hash="fixture")
                session.add(user)
                session.flush()
                headers[name] = {"Authorization": "Bearer " + issue_token(user, settings).access_token}

        def request(actor, method, path, **kwargs):
            async def send():
                async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://test") as client:
                    return await client.request(method, "/api/v1" + path, headers=headers.get(actor, {}), **kwargs)
            return asyncio.run(send())
        yield request, mock


def upload(send, actor, path, payload, name="cours.pdf"):
    return send(actor, "POST", path, files={"file": (name, payload, "application/pdf")})


def test_guides_and_personal_access(gateway, pdf, db, tmp_path):
    send, mock = gateway
    guide = upload(send, "ADMIN", "/university/documents", pdf)
    assert guide.status_code == 201, guide.text
    public = guide.json()
    assert public["visibility"] == "UNIVERSITY" and public["status"] == "ready"
    assert public in send("Bob", "GET", "/university/documents").json()["items"]
    assert upload(send, "Alice", "/university/documents", pdf).status_code == 403
    assert upload(send, "ADMIN", "/me/documents", pdf).status_code == 403
    assert send(None, "GET", "/university/documents").status_code == 401
    response = upload(send, "Alice", "/me/documents", pdf, "../cours.pdf")
    assert response.status_code == 201
    private = response.json()
    did = private["document_id"]
    assert private["visibility"] == "PERSONAL" and private["filename"] == "cours.pdf"
    assert private in send("Alice", "GET", "/me/documents").json()["items"]
    assert private not in send("Bob", "GET", "/me/documents").json()["items"]
    for actor in ["Bob", "ADMIN"]:
        for suffix in ["", "/file"]:
            assert send(actor, "GET", f"/documents/{did}{suffix}").status_code == 404
    assert send("Alice", "GET", f"/documents/{did}/file").content == pdf
    assert send("Bob", "DELETE", f"/me/documents/{did}").status_code == 404
    assert send("Alice", "DELETE", f"/university/documents/{public['document_id']}").status_code == 403
    assert send("Alice", "POST", f"/documents/{did}/retry").status_code == 409
    with transaction(db) as session:
        doc = session.get(Document, UUID(did))
        assert doc.course_id is None
        assert str(doc.owner_id).encode() == mock.indexed[-1]["owner_id"]
        assert mock.indexed[-1]["file"] == pdf
        assert mock.indexed[-1]["visibility"] == b"PERSONAL"
    assert len(list(tmp_path.glob("*.pdf"))) == 2
    assert send("Alice", "DELETE", f"/me/documents/{did}").status_code == 204
    assert send("Alice", "GET", f"/documents/{did}").status_code == 404
    assert not (tmp_path / f"{did}.pdf").exists()


@pytest.mark.parametrize("mode,status", [("offline", 503), ("timeout", 504), ("wrong_id", 502)])
def test_index_failure_and_retry(gateway, pdf, tmp_path, mode, status):
    send, mock = gateway
    mock.mode = mode
    result = upload(send, "ADMIN", "/university/documents", pdf)
    assert result.status_code == status
    did = result.json()["error"]["document_id"]
    assert (tmp_path / f"{did}.pdf").read_bytes() == pdf
    doc = send("ADMIN", "GET", f"/documents/{did}").json()
    assert doc["status"] == "failed" and doc["chunk_count"] == 0
    assert send("Alice", "GET", f"/documents/{did}").status_code == 404
    mock.mode = "confirm"
    retried = send("ADMIN", "POST", f"/documents/{did}/retry")
    assert retried.status_code == 200 and retried.json()["document_id"] == did
    assert retried.json()["chunk_count"] == 2
    mock.mode = "down"
    path = f"/university/documents/{did}"
    assert send("ADMIN", "DELETE", path).status_code == 503
    assert send("ADMIN", "GET", f"/documents/{did}/file").status_code == 404
    assert send("ADMIN", "POST", f"/documents/{did}/retry").status_code == 404
    mock.mode = "confirm"
    assert send("ADMIN", "DELETE", path).status_code == 204
    assert send("ADMIN", "DELETE", path).status_code == 204
    assert mock.purged[-1] == f"/internal/v1/documents/{did}/chunks"
    assert not (tmp_path / f"{did}.pdf").exists()


@pytest.mark.parametrize("name,content,status", [
    ("bad.pdf", b"not PDF", 422), ("broken.pdf", b"%PDF-1.7\ninvalid", 422),
    ("large.pdf", b"x" * 2049, 413), ("bad.txt", b"text", 415),
])
def test_rejected_upload_is_not_persisted(gateway, db, tmp_path, name, content, status):
    send, mock = gateway
    assert upload(send, "Alice", "/me/documents", content, name).status_code == status
    with transaction(db) as session:
        assert session.scalar(select(Document).where(Document.filename == name)) is None
    assert not list(tmp_path.iterdir()) and not mock.indexed


def test_form_limits_and_server_owned_metadata(gateway, pdf):
    send, mock = gateway
    path = "/me/documents"
    response = send("Alice", "POST", path, files={"file": ("x.pdf", pdf, "application/pdf")},
                    data={"visibility": "UNIVERSITY"})
    assert response.status_code == 422
    assert upload(send, "Alice", path, b"x" * 70000).status_code == 413
    assert not mock.indexed


def test_late_confirmation_after_revocation(gateway, pdf, db):
    from datetime import UTC, datetime

    send, mock = gateway
    def revoke_while_peer_works(document_id):
        with transaction(db) as session:
            session.get(Document, document_id).deleted_at = datetime.now(UTC)

    mock.on_index = revoke_while_peer_works
    result = upload(send, "ADMIN", "/university/documents", pdf)
    assert result.status_code == 409
    did = result.json()["error"]["document_id"]
    assert send("ADMIN", "GET", f"/documents/{did}").status_code == 404
    with transaction(db) as session:
        assert session.get(Document, UUID(did)).chunk_count == 0


def test_storage_failure_rolls_back_metadata(gateway, tmp_path, pdf, db):
    send, mock = gateway
    # Une collision avec un fichier empêche la création du répertoire de stockage.
    from services.api_gateway.app.core.security import auth_settings
    config = app.dependency_overrides[auth_settings]()
    config.upload_dir = tmp_path / "occupied"
    config.upload_dir.write_text("fixture")
    result = upload(send, "Alice", "/me/documents", pdf, "storage-failure.pdf")
    assert result.status_code == 503
    assert config.upload_dir.read_text() == "fixture"
    with transaction(db) as session:
        assert session.scalar(select(Document).where(Document.filename == "storage-failure.pdf")) is None
    assert not mock.indexed
