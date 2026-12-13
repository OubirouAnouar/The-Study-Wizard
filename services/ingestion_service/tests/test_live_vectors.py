"""Tests d'intégration. Exigent le modèle local et le serveur Qdrant."""
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from time import monotonic, sleep
from uuid import uuid4

import numpy as np
import pytest

from services.ingestion_service.app.core.config import Settings
from services.ingestion_service.app.core.errors import IngestionError
from services.ingestion_service.app.processors.indexing import Indexer
from services.ingestion_service.app.repositories.vectors import document_filter


@pytest.fixture(scope="module")
def indexer(tmp_path_factory):
    settings = Settings(ingestion_state_dir=tmp_path_factory.mktemp("state"), chunk_tokens=16,
                        chunk_overlap=4, embedding_batch_size=2, qdrant_collection=f"test_ingestion_{uuid4().hex}")
    indexer = Indexer(settings)
    try:
        yield indexer
    finally:
        if indexer.store.client.collection_exists(settings.qdrant_collection):
            indexer.store.client.delete_collection(settings.qdrant_collection)
        indexer.store.client.close()


def test_model_and_chunks(indexer):
    did = uuid4()
    text = "La recherche documentaire utilise les pages du cours. " * 8
    chunks = indexer.encoder.chunks(did, [(2, text)])
    assert chunks == indexer.encoder.chunks(did, [(2, text)])
    assert len(chunks) > 2 and all(page == 2 for _, page, _ in chunks)
    tokenizer = indexer.encoder.load().tokenizer
    for _, _, passage in chunks:
        assert len(tokenizer(passage).input_ids) <= 18
    offsets = tokenizer(text, add_special_tokens=False, return_offsets_mapping=True)["offset_mapping"]
    assert chunks[0][2] == text[:offsets[15][1]].strip()
    assert chunks[1][2].startswith(text[offsets[12][0]:offsets[15][1]].strip())
    vectors = np.array(indexer.encoder.encode([chunks[0][2], "Une autre question."]))
    assert vectors.shape == (2, 384)
    assert np.allclose(np.linalg.norm(vectors, axis=1), 1, atol=1e-5)
    assert not np.allclose(vectors[0], vectors[1])


@pytest.mark.parametrize("visibility", ["UNIVERSITY", "PERSONAL"])
def test_real_index_retry_purge(indexer, pdf, visibility):
    did, owner = uuid4(), uuid4()
    original = pdf("La premiere page.", "La deuxieme page.")
    for _ in range(2):
        assert indexer.index(did, owner, visibility, original) == 2
    store = indexer.store
    points, _ = store.client.scroll(store.name, scroll_filter=document_filter(did), with_vectors=True)
    assert sorted(p.payload["page_number"] for p in points) == [1, 2]
    for point in points:
        assert point.payload["chunk_id"] == point.id and len(point.vector) == 384
        assert point.payload["visibility"] == visibility and point.payload["owner_id"] == str(owner)
    assert indexer.index(did, owner, visibility, pdf("Un passage remplace les deux.")) == 1
    for _ in range(2):
        indexer.purge(did)
        assert store.count(did) == 0


def test_partial_write_retried(indexer, monkeypatch, pdf):
    did, owner = uuid4(), uuid4()
    original = pdf("page un", "page deux", "page trois")
    write = indexer.store.write
    with monkeypatch.context() as patch:
        def fail_second(points):
            if indexer.store.count(did):
                raise IngestionError(503, "WRITE_UNCONFIRMED", "Panne simulée")
            write(points)
        patch.setattr(indexer.store, "write", fail_second)
        with pytest.raises(IngestionError):
            indexer.index(did, owner, "PERSONAL", original)
    assert indexer.store.count(did) == 2
    assert indexer.index(did, owner, "PERSONAL", original) == 3
    assert indexer.store.count(did) == 3


def test_revoke_during_write(indexer, monkeypatch, pdf):
    did, owner = uuid4(), uuid4()
    before_write, resume = Event(), Event()
    write = indexer.store.write

    def paused(points):
        before_write.set()
        assert resume.wait(20)
        write(points)

    monkeypatch.setattr(indexer.store, "write", paused)
    with ThreadPoolExecutor(2) as pool:
        future = pool.submit(indexer.index, did, owner, "PERSONAL", pdf("cours"))
        assert before_write.wait(30)
        purge = pool.submit(indexer.purge, did)
        deadline = monotonic() + 10
        while not indexer.marker(did).exists() and monotonic() < deadline:
            sleep(.02)
        resume.set()
        with pytest.raises(IngestionError) as exc:
            future.result()
        assert exc.value.status == 409
        purge.result()
    assert indexer.store.count(did) == 0
