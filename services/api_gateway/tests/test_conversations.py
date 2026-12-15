import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from uuid import UUID, uuid4

import pytest
from sqlalchemy import event, select
from sqlalchemy.exc import OperationalError

from services.api_gateway.app.core.database import transaction
from services.api_gateway.app.core.security import auth_settings
from services.api_gateway.app.main import app
from services.api_gateway.app.models.entities import Citation, Conversation, Document, Message
from services.api_gateway.tests.test_documents import gateway, pdf, upload


@pytest.fixture
def chat(gateway, pdf, db):
    send, _ = gateway
    settings = app.dependency_overrides[auth_settings]()
    ids = [str(uuid4()), str(uuid4())]
    state = {"mode": "ok", "calls": [], "ids": ids}

    class Peer(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            state["calls"].append((self.path, body))
            mode = state["mode"]
            status = 200
            if self.path.endswith("/search"):
                doc = body["document_ids"][0]
                passages = [dict(document_id=doc, chunk_id=chunk, page_number=i+1,
                                 text=f"Texte {i+1}", score=0.9) for i, chunk in enumerate(ids)]
                if mode == "foreign":
                    passages[0]["document_id"] = str(uuid4())
                if mode == "duplicate":
                    passages[0]["chunk_id"] = ids[1]
                reply = {"passages": [] if mode == "empty" else passages}
                if mode == "retrieval_down":
                    status = 503
            else:
                assert set(body) == {"question", "passages"}
                reply = {"answer": "Deux [1]. Un [2].", "cited_chunk_ids": ids[::-1]}
                if mode == "bad_id":
                    reply["cited_chunk_ids"][0] = str(uuid4())
                if mode == "bad_marker":
                    reply["answer"] = "Deux [3]."
                if mode == "insufficient":
                    reply = {"answer": "Information insuffisante.", "cited_chunk_ids": []}
                if mode in ("quota", "provider", "generation_down", "timeout"):
                    status = 504 if mode == "timeout" else 503
                    reply = {"error": {"code": "LLM_RATE_LIMIT" if mode == "quota" else "LLM_UNAVAILABLE"}}
                if mode == "withdraw":
                    with transaction(db) as session:
                        session.get(Document, UUID(body["passages"][0]["document_id"])).deleted_at = datetime.now(UTC)
            self.send_response(status)
            self.end_headers()
            self.wfile.write(json.dumps(reply).encode())

    with ThreadingHTTPServer(("127.0.0.1", 0), Peer) as server:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        settings.retrieval_service_url = settings.generation_service_url = f"http://127.0.0.1:{server.server_port}"
        try:
            created = send("Alice", "POST", "/conversations", json={"title": " Révision "})
            assert created.status_code == 201 and created.json()["title"] == "Révision"
            path = "/conversations/" + created.json()["conversation_id"]
            doc = upload(send, "Alice", "/me/documents", pdf).json()["document_id"]
            query = {"question": "Que dit le cours ?", "scope": "PERSONAL", "document_ids": [doc]}
            yield send, path, query, state
        finally:
            server.shutdown()
            worker.join()


def test_private_lifecycle(chat, db):
    send, path, query, state = chat
    convo = send("Alice", "GET", path).json()
    assert convo in send("Alice", "GET", "/conversations").json()["items"]
    assert send("Bob", "GET", "/conversations").json()["items"] == []
    for method, url, body in [("GET", path, {}), ("GET", path+"/messages", {}),
                              ("DELETE", path, {}), ("POST", path+"/messages", {"json": query})]:
        assert send("Bob", method, url, **body).status_code == 404
    assert send(None, "GET", path).status_code == 401
    assert send("ADMIN", "GET", path).status_code == 403
    assert send("Alice", "POST", path+"/messages", json=query | {"scope": "UNIVERSITY"}).status_code == 404
    assert send("Alice", "POST", path+"/messages", json=query | {"owner_id": str(uuid4())}).status_code == 422
    assert state["calls"] == []
    reply = send("Alice", "POST", path+"/messages", json=query)
    assert reply.status_code == 201, reply.text
    messages = reply.json()["messages"]
    assert send("Alice", "GET", path+"/messages").json()["items"] == messages
    citations = messages[1]["citations"]
    assert messages[1]["outcome"] == "answered" and [c["chunk_id"] for c in citations] == state["ids"][::-1]
    assert [(c["page_number"], c["passage"]) for c in citations] == [(2, "Texte 2"), (1, "Texte 1")]
    assert all(c["available"] and c["document_id"] == query["document_ids"][0] for c in citations)
    assert send("Alice", "DELETE", "/me/documents/"+query["document_ids"][0]).status_code == 204
    old = send("Alice", "GET", path+"/messages").json()["items"][1]["citations"]
    assert all(not c["available"] and c["passage"] is None and c["filename"] is None for c in old)
    assert send("Alice", "DELETE", path).status_code == 204
    assert send("Alice", "GET", path+"/messages").status_code == 404
    with transaction(db) as session:
        assert session.get(Conversation, UUID(convo["conversation_id"])) is None
        assert session.get(Message, UUID(messages[1]["message_id"])) is None
        assert not session.scalars(select(Citation).where(Citation.message_id == UUID(messages[1]["message_id"]))).all()


@pytest.mark.parametrize("mode,status", [("withdraw", 404), ("foreign", 502), ("duplicate", 502),
                                        ("bad_id", 502), ("bad_marker", 502), ("retrieval_down", 503),
                                        ("provider", 503), ("generation_down", 503), ("quota", 503), ("timeout", 504)])
def test_failed_turn_is_atomic(chat, mode, status):
    send, path, query, state = chat
    state["mode"] = mode
    result = send("Alice", "POST", path+"/messages", json=query)
    assert result.status_code == status
    if mode == "quota":
        assert "Quota" in result.json()["error"]["message"]
    assert send("Alice", "GET", path+"/messages").json()["items"] == []


@pytest.mark.parametrize("mode,calls", [("empty", 1), ("insufficient", 2)])
def test_no_context(chat, mode, calls):
    send, path, query, state = chat
    state["mode"] = mode
    result = send("Alice", "POST", path+"/messages", json=query)
    answer = result.json()["messages"][1]
    assert answer["outcome"] == "no_context" and answer["citations"] == [] and answer["text"]
    assert len(state["calls"]) == calls


def test_concurrent_turn_positions(chat):
    send, path, query, _ = chat
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(lambda _: send("Alice", "POST", path+"/messages", json=query), range(2)))
    assert [r.status_code for r in results] == [201, 201]
    messages = send("Alice", "GET", path+"/messages").json()["items"]
    assert [m["position"] for m in messages] == [1, 2, 3, 4]
    assert [m["role"] for m in messages] == ["user", "assistant"] * 2


def test_sql_failure_after_citation_insert_rolls_back_chat(chat):
    send, path, query, _ = chat

    def fail_write(mapper, connection, citation):
        raise OperationalError("recette", {}, RuntimeError("incident simulé"))

    event.listen(Citation, "after_insert", fail_write)
    try:
        reply = send("Alice", "POST", path+"/messages", json=query)
    finally:
        event.remove(Citation, "after_insert", fail_write)
    assert reply.status_code == 503 and reply.json()["error"]["code"] == "DATABASE_UNAVAILABLE"
    assert send("Alice", "GET", path+"/messages").json()["items"] == []
    retry = send("Alice", "POST", path+"/messages", json=query)
    assert [m["position"] for m in retry.json()["messages"]] == [1, 2]
