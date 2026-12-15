"""Recette complète avec Groq, exclusivement sur des PDF synthétiques."""
from contextlib import ExitStack
import hashlib
import json
import os
from time import monotonic
from uuid import UUID

import httpx
import pytest
from sqlalchemy import select

from services.api_gateway.app.core.database import transaction
from services.api_gateway.app.models.entities import Citation, Message
from test_pdf_ingestion import actors, api, db, demo_pdf


def vector_snapshot():
    collection = os.getenv("QDRANT_COLLECTION", "study_wizard_minilm_v1")
    points = []
    offset = None
    with httpx.Client(base_url=os.getenv("QDRANT_URL", "http://127.0.0.1:6333"), trust_env=False) as client:
        while True:
            body = dict(limit=100, with_vector=True, with_payload=True, offset=offset)
            page = client.post(f"/collections/{collection}/points/scroll", json=body).raise_for_status().json()["result"]
            points.extend(page["points"])
            offset = page["next_page_offset"]
            if offset is None:
                break
    data = json.dumps(points, sort_keys=True, separators=(",", ":")).encode()
    return len(points), hashlib.sha256(data).hexdigest()


@pytest.mark.skipif(os.getenv("GENERATION_RECIPE") != "provider", reason="Envoi externe sur demande.")
def test_live_chat(api, actors, db):
    admin, alice, bob = actors
    first = vector_snapshot()
    source_text = "La bibliotheque ouvre a neuf heures le lundi matin."
    question = "À quelle heure ouvre la bibliothèque le lundi ?"
    second_question = "Quand la bibliothèque ouvre-t-elle ses portes le lundi matin ?"
    def remove(path, headers):
        assert api.delete(path, headers=headers).status_code == 204

    with ExitStack() as cleanup:
        def check_vectors():
            assert vector_snapshot() == first
            print(f"Qdrant après nettoyage : {first[0]} points, SHA-256 {first[1]}")
        cleanup.callback(check_vectors)
        convos = "/api/v1/conversations"
        cid = api.post(convos, headers=alice, json={"title": "Recette 08.3"}).raise_for_status().json()["conversation_id"]
        convo = f"{convos}/{cid}"
        cleanup.callback(remove, convo, alice)
        assert api.get(convo+"/messages", headers=bob).status_code == 404
        assert api.delete(convo, headers=bob).status_code == 404
        expected = []
        bob_id = api.post(convos, headers=bob, json={"title": "Isolation"}).raise_for_status().json()["conversation_id"]
        cleanup.callback(remove, f"{convos}/{bob_id}", bob)
        for scope, path, uploader in [("PERSONAL", "/api/v1/me/documents", alice),
                                     ("UNIVERSITY", "/api/v1/university/documents", admin)]:
            filename = "recette-" + scope.lower() + ".pdf"
            doc = api.post(path, headers=uploader, files={"file": (filename, demo_pdf([source_text]), "application/pdf")}
                           ).raise_for_status().json()["document_id"]
            cleanup.callback(remove, f"{path}/{doc}", uploader)
            query = dict(question=question, scope=scope, document_ids=[doc])
            assert api.post(convo+"/messages", headers=bob, json=query).status_code == 404
            if scope == "PERSONAL":
                assert api.post(f"{convos}/{bob_id}/messages", headers=bob, json=query).status_code == 404
            for wording in (question, second_question):
                start = monotonic()
                reply = api.post(convo+"/messages", headers=alice, json=query | {"question": wording})
                duration = monotonic() - start
                assert reply.status_code == 201, reply.text
                messages = reply.json()["messages"]
                expected.extend(messages)
                answer = messages[1]
                assert answer["outcome"] == "answered" and "[1]" in answer["text"]
                assert any(t in answer["text"].lower() for t in ("neuf", "9"))
                citation, = answer["citations"]
                assert citation["available"] and (citation["document_id"], citation["page_number"],
                        citation["passage"], citation["filename"]) == (doc, 1, source_text, filename)
                with transaction(db) as session:
                    mid = UUID(answer["message_id"])
                    assert session.get(Message, mid).text == answer["text"]
                    saved = session.scalars(select(Citation).where(Citation.message_id == mid)).one()
                    assert (str(saved.chunk_id), str(saved.document_id), saved.page_number, saved.position) == (
                        citation["chunk_id"], doc, 1, 1)
                print(f'{scope} {duration:.3f} s | {answer["text"]} | {doc} p.1 | {citation["chunk_id"]}')
        assert api.get(convo+"/messages", headers=alice).raise_for_status().json()["items"] == expected
        assert len(expected) == 8
