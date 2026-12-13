from itertools import batched

from filelock import FileLock
from qdrant_client.models import PointStruct

from ..core.errors import IngestionError
from ..repositories.vectors import VectorStore
from .embeddings import Encoder
from .pdf import pages


class Indexer:
    def __init__(self, settings):
        self.state = settings.ingestion_state_dir
        self.encoder = Encoder(settings)
        self.store = VectorStore(settings)
        self.batch = settings.embedding_batch_size

    def lock(self, document_id):
        self.state.mkdir(parents=True, exist_ok=True)
        return FileLock(self.state / f"{document_id}.lock", timeout=90)

    def marker(self, document_id):
        return self.state / f"{document_id}.revoked"

    def check_active(self, document_id):
        if self.marker(document_id).exists():
            raise IngestionError(409, "DOCUMENT_REVOKED", "Document révoqué.")

    def index(self, document_id, owner_id, visibility, data):
        with self.lock(document_id):
            self.check_active(document_id)
            chunks = self.encoder.chunks(document_id, pages(data))
            if not chunks:
                raise IngestionError(422, "PDF_NO_TEXT", "PDF sans passage exploitable.")
            # Une reprise remplace aussi les passages résiduels d'une tentative interrompue.
            self.store.remove(document_id)
            for batch in batched(chunks, self.batch):
                self.check_active(document_id)
                vectors = self.encoder.encode([text for _, _, text in batch])
                points = [PointStruct(id=chunk_id, vector=vector, payload={
                    "document_id": str(document_id), "owner_id": str(owner_id), "visibility": visibility,
                    "page_number": page, "text": text, "chunk_id": chunk_id,
                }) for (chunk_id, page, text), vector in zip(batch, vectors, strict=True)]
                self.store.write(points)
            self.check_active(document_id)
            if self.store.count(document_id) != len(chunks):
                raise IngestionError(503, "COUNT_MISMATCH", "Nombre de passages non confirmé.")
            return len(chunks)

    def purge(self, document_id):
        lock = self.lock(document_id)
        # Persiste même si le verrou expire ou si Qdrant est arrêté.
        self.marker(document_id).touch(exist_ok=True)
        with lock:
            self.store.remove(document_id)
            if self.store.count(document_id):
                raise IngestionError(503, "PURGE_PENDING", "Purge incomplète.")
