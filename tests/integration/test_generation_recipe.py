"""Recette sur PDF synthétique. GENERATION_RECIPE=provider active l'envoi externe."""
import os
from time import monotonic

import httpx
import pytest

from test_pdf_ingestion import actors, api, db, demo_pdf  # fixtures SQL et Gateway isolées


@pytest.mark.skipif(os.getenv("GENERATION_RECIPE") not in {"missing-key", "provider"},
                    reason="Choisir explicitement le mode de recette.")
def test_retrieved_context_to_generation(api, actors):
    admin, student, _ = actors
    path = "/api/v1/university/documents"
    pdf = demo_pdf(["La bibliotheque ouvre a neuf heures le lundi matin."])
    result = api.post(path, headers=admin, files={"file": ("horaires-demo.pdf", pdf, "application/pdf")})
    doc = result.raise_for_status().json()["document_id"]
    try:
        question = "À quelle heure ouvre la bibliothèque le lundi ?"
        retrieval = api.post("/api/v1/search", headers=student, json={
            "question": question, "scope": "UNIVERSITY", "document_ids": [doc]})
        passages = retrieval.raise_for_status().json()["passages"]
        assert len(passages) == 1 and passages[0]["document_id"] == doc and passages[0]["page_number"] == 1
        assert passages[0]["text"] == "La bibliotheque ouvre a neuf heures le lundi matin."
        with httpx.Client(timeout=90, trust_env=False) as client:
            start = monotonic()
            reply = client.post("http://127.0.0.1:8003/internal/v1/generate",
                                json={"question": question, "passages": passages})
            elapsed = monotonic() - start
        if os.environ["GENERATION_RECIPE"] == "missing-key":
            assert reply.status_code == 503 and reply.json()["error"]["code"] == "LLM_NOT_CONFIGURED"
            print(f"Refus local sans clé après {elapsed:.3f} s, un passage réel.")
        else:
            answer = reply.raise_for_status().json()
            assert answer["cited_chunk_ids"] == [passages[0]["chunk_id"]]
            assert "[1]" in answer["answer"] and any(t in answer["answer"].lower() for t in ("neuf", "9"))
            print(f"Génération distante en {elapsed:.3f} s. {answer['answer']} (page 1)")
    finally:
        assert api.delete(f"{path}/{doc}", headers=admin).status_code == 204
