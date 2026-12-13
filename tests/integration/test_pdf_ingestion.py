"""Recette HTTP réelle. Lancer Ingestion Service et Qdrant, puis utiliser le Python Gateway."""
import os
from io import BytesIO
import secrets
import subprocess
import sys
from time import monotonic, sleep
from uuid import UUID, uuid4

import httpx
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from services.api_gateway.app.core.security import passwords
from services.api_gateway.app.core.database import transaction
from services.api_gateway.app.models.entities import Document, User
from services.api_gateway.tests.conftest import db  # fixture PostgreSQL isolée et migrée


def demo_pdf(phrases=("La passerelle controle les documents du cours.", "Les passages gardent leur numero de page.")):
    writer = PdfWriter()
    font = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"),
                             NameObject("/BaseFont"): NameObject("/Helvetica")})
    for phrase in phrases:
        page = writer.add_blank_page(width=600, height=800)
        page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"):
                                             DictionaryObject({NameObject("/F1"): font})})
        stream = DecodedStreamObject()
        stream.set_data(f"BT /F1 12 Tf 40 750 Td ({phrase}) Tj ET".encode("ascii"))
        page[NameObject("/Contents")] = writer._add_object(stream)
    out = BytesIO()
    writer.write(out)
    return out.getvalue()


def test_gateway_index_sql_and_qdrant(db, tmp_path):
    import socket

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    env = {**os.environ, "DATABASE_URL": db.url.render_as_string(hide_password=False),
           "JWT_SECRET": secrets.token_urlsafe(48), "UPLOAD_DIR": str(tmp_path)}
    gateway = subprocess.Popen([sys.executable, "-m", "uvicorn", "services.api_gateway.app.main:app",
                                "--host", "127.0.0.1", "--port", str(port)], env=env)
    try:
        with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=150, trust_env=False) as api:
            deadline = monotonic() + 30
            while monotonic() < deadline:
                try:
                    if api.get("/health").is_success:
                        break
                except httpx.ConnectError:
                    pass
                sleep(.2)
            else:
                raise AssertionError("La passerelle de recette ne répond pas.")
            validate_uploads(api, db)
    finally:
        gateway.terminate()
        gateway.wait(timeout=15)


def validate_uploads(api, db):
    password = secrets.token_urlsafe(24)
    admin, alice, bob = [f"{uuid4().hex}@example.org" for _ in range(3)]
    with transaction(db) as session:
        session.add(User(email=admin, password_hash=passwords.hash(password), role="ADMIN"))
    for student in (alice, bob):
        assert api.post("/api/v1/auth/register", json={"name": "Etudiant", "email": student,
                                                       "password": password}).status_code == 201

    def login(email):
        token = api.post("/api/v1/auth/login", json={"email": email, "password": password}).raise_for_status().json()
        return {"Authorization": "Bearer " + token["access_token"]}

    admin_headers, alice_headers, bob_headers = map(login, (admin, alice, bob))
    qdrant = os.getenv("QDRANT_URL", "http://127.0.0.1:6333")
    collection = os.getenv("QDRANT_COLLECTION", "study_wizard_minilm_v1")
    pdf = demo_pdf()
    blank = api.post("/api/v1/me/documents", headers=alice_headers,
                     files={"file": ("sans-texte.pdf", demo_pdf([""]), "application/pdf")})
    assert blank.status_code == 422 and blank.json()["error"]["code"] == "PDF_NO_TEXT"
    blank_id = blank.json()["error"]["document_id"]
    assert api.delete(f"/api/v1/me/documents/{blank_id}", headers=alice_headers).status_code == 204
    with httpx.Client(base_url=qdrant, trust_env=False) as vectors:
        for visibility, path, headers in [("UNIVERSITY", "/api/v1/university/documents", admin_headers),
                                          ("PERSONAL", "/api/v1/me/documents", alice_headers)]:
            start = monotonic()
            uploaded = api.post(path, headers=headers, files={"file": ("mission-07.pdf", pdf, "application/pdf")})
            elapsed = monotonic() - start
            assert uploaded.status_code == 201, uploaded.text
            doc = uploaded.json()
            did = doc["document_id"]
            try:
                with transaction(db) as session:
                    row = session.get(Document, UUID(did))
                    assert row.status == doc["status"] == "ready"
                    assert row.chunk_count == doc["chunk_count"] == 2
                    owner = str(row.owner_id)
                selection = {"must": [{"key": "document_id", "match": {"value": did}}]}
                points = vectors.post(f"/collections/{collection}/points/scroll", json={"filter": selection,
                                      "with_vector": True}).raise_for_status().json()["result"]["points"]
                assert len(points) == doc["chunk_count"]
                assert sorted(p["payload"]["page_number"] for p in points) == [1, 2]
                for point in points:
                    assert len(point["vector"]) == 384
                    payload = point["payload"]
                    assert payload["owner_id"] == owner and payload["visibility"] == visibility
                    assert payload["text"] and payload["chunk_id"] == point["id"]
                student_list = api.get(path, headers=alice_headers).raise_for_status().json()["items"]
                assert doc in student_list
                expected = 200 if visibility == "UNIVERSITY" else 404
                assert api.get(f"/api/v1/documents/{did}/file", headers=bob_headers).status_code == expected
                print(f"{visibility}: {len(pdf)} octets, {len(points)} passages, upload HTTP {elapsed:.3f} s")
            finally:
                assert api.delete(f"{path}/{did}", headers=headers).status_code == 204
            assert vectors.post(f"/collections/{collection}/points/count", json={"filter": selection, "exact": True}
                                ).raise_for_status().json()["result"]["count"] == 0
            assert api.get(f"/api/v1/documents/{did}", headers=headers).status_code == 404
