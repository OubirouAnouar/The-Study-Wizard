from uuid import uuid4

import numpy as np
import pytest
from qdrant_client import models
from fastapi import HTTPException

from services.retrieval_service.app.core.config import Settings
from services.retrieval_service.app.repositories.passages import PassageRepository
from services.retrieval_service.app.schemas.search import SearchRequest
from services.retrieval_service.app.services.encoder import Encoder

TEXTS = ["La bibliothèque ouvre à neuf heures le lundi matin.",
         "Les livres peuvent être empruntés à la bibliothèque pour deux semaines.",
         "La photosynthèse transforme la lumière en énergie chimique."]
QUESTION = "À quelle heure ouvre la bibliothèque le lundi ?"


@pytest.fixture(scope="module")
def dataset():
    settings = Settings(qdrant_collection="test_retrieval_" + uuid4().hex, search_top_k=2, search_min_score=-1)
    repo = PassageRepository(settings)
    encoder = Encoder(settings)
    vectors = [encoder.encode(text) for text in TEXTS]
    alice, bob, guide, second, private, foreign = [uuid4() for _ in range(6)]
    repo.client.create_collection(settings.qdrant_collection, vectors_config=models.VectorParams(size=384, distance="Cosine"))
    try:
        points = []
        for doc, scope, owner in [(guide, "UNIVERSITY", bob), (second, "UNIVERSITY", bob),
                                  (private, "PERSONAL", alice), (foreign, "PERSONAL", bob)]:
            for page, (text, vector) in enumerate(zip(TEXTS, vectors), 1):
                pid = str(uuid4())
                points.append(models.PointStruct(id=pid, vector=vector, payload={
                    "chunk_id": pid, "document_id": str(doc), "page_number": page,
                    "visibility": scope, "owner_id": str(owner), "text": text}))
        repo.client.upsert(settings.qdrant_collection, points, wait=True)
        yield repo, encoder, alice, guide, second, private, foreign
    finally:
        repo.client.delete_collection(settings.qdrant_collection)
        repo.client.close()


def test_ranking_and_threshold(dataset):
    repo, encoder, alice, guide, _, private, _ = dataset
    vector = encoder.encode(QUESTION)
    assert len(vector) == 384 and np.isclose(np.linalg.norm(vector), 1)
    request = SearchRequest(question=QUESTION, scope="UNIVERSITY", requester_id=alice, document_ids=[guide, private])
    results = repo.search(request, vector)
    assert len(results) == 2 and all(p.document_id == guide for p in results)
    assert results[0].page_number == 1 and results[0].score > results[1].score
    off_topic = encoder.encode("Comment réparer le moteur diesel de ma voiture ?")
    unrelated = repo.search(request, off_topic)
    print("scores", [p.score for p in results], "hors sujet", [p.score for p in unrelated])
    configured = PassageRepository(Settings(qdrant_collection=repo.settings.qdrant_collection))
    assert configured.search(request, vector)[0].text == TEXTS[0]
    assert configured.search(request, off_topic) == []


def test_personal_intersection(dataset):
    repo, encoder, alice, guide, _, private, foreign = dataset
    query = SearchRequest(question=QUESTION, scope="PERSONAL", requester_id=alice, document_ids=[private, foreign, guide])
    vector = encoder.encode(QUESTION)
    assert {p.document_id for p in repo.search(query, vector)} == {private}
    assert repo.search(query.model_copy(update={"document_ids": [foreign]}), vector) == []


def test_missing_collection(dataset):
    _, encoder, alice, guide, *_ = dataset
    repo = PassageRepository(Settings(qdrant_collection="missing_" + uuid4().hex))
    request = SearchRequest(question=QUESTION, scope="UNIVERSITY", requester_id=alice, document_ids=[guide])
    with pytest.raises(HTTPException) as error:
        repo.search(request, encoder.encode(QUESTION))
    assert error.value.status_code == 503
