from contextlib import contextmanager
from threading import Lock

import httpx
from qdrant_client import QdrantClient, models
from qdrant_client.http.exceptions import ResponseHandlingException, UnexpectedResponse

from ..core.config import DIMENSION
from ..core.errors import IngestionError


@contextmanager
def qdrant_errors():
    try:
        yield
    except (ResponseHandlingException, UnexpectedResponse, httpx.HTTPError) as exc:
        cause = getattr(exc, "source", exc)
        if isinstance(cause, httpx.TimeoutException) or getattr(exc, "status_code", 0) in (408, 504):
            raise IngestionError(504, "QDRANT_TIMEOUT", "Délai Qdrant dépassé.") from exc
        raise IngestionError(503, "QDRANT_UNAVAILABLE", "Index Qdrant indisponible.") from exc


def document_filter(document_id):
    return models.Filter(must=[models.FieldCondition(key="document_id",
                         match=models.MatchValue(value=str(document_id)))])


class VectorStore:
    def __init__(self, settings):
        self.name = settings.qdrant_collection
        self.client = QdrantClient(url=settings.qdrant_url, timeout=settings.qdrant_timeout_seconds,
                                   check_compatibility=False)
        self.lock = Lock()
        self.initialized = False

    def prepare(self):
        with self.lock, qdrant_errors():
            if self.initialized:
                return
            if not self.client.collection_exists(self.name):
                try:
                    self.client.create_collection(self.name, vectors_config=models.VectorParams(
                        size=DIMENSION, distance=models.Distance.COSINE))
                except UnexpectedResponse as exc:
                    if exc.status_code != 409:
                        raise
            info = self.client.get_collection(self.name)
            vector = info.config.params.vectors
            if not isinstance(vector, models.VectorParams) or (vector.size, vector.distance) != (
                    DIMENSION, models.Distance.COSINE):
                raise IngestionError(503, "PROFILE_MISMATCH", "Profil de collection Qdrant incompatible.")
            for key in ("document_id", "owner_id", "visibility"):
                if key not in info.payload_schema:
                    completed(self.client.create_payload_index(self.name, key, models.PayloadSchemaType.KEYWORD,
                                                               wait=True))
                elif info.payload_schema[key].data_type != models.PayloadSchemaType.KEYWORD:
                    raise IngestionError(503, "PROFILE_MISMATCH", "Index de métadonnées incompatible.")
            self.initialized = True

    def remove(self, document_id):
        self.prepare()
        with qdrant_errors():
            completed(self.client.delete(self.name, document_filter(document_id), wait=True,
                                         ordering=models.WriteOrdering.STRONG))

    def count(self, document_id):
        with qdrant_errors():
            return self.client.count(self.name, count_filter=document_filter(document_id), exact=True).count

    def write(self, points):
        with qdrant_errors():
            completed(self.client.upsert(self.name, points, wait=True, ordering=models.WriteOrdering.STRONG))


def completed(result):
    if result.status != models.UpdateStatus.COMPLETED:
        raise IngestionError(503, "WRITE_UNCONFIRMED", "Écriture Qdrant non confirmée.")
