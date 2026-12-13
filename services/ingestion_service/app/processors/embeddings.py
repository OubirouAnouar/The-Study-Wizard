from threading import Lock
from uuid import UUID, uuid5

import numpy as np
from huggingface_hub import snapshot_download

from ..core.config import DIMENSION, MAX_SEQUENCE, MODEL, REVISION, Settings
from ..core.errors import IngestionError


def prepare_model(settings):
    # Une fois le snapshot complet préparé, les redémarrages fonctionnent hors ligne.
    return snapshot_download(MODEL, revision=REVISION, cache_dir=settings.model_cache,
                             allow_patterns=["*.json", "*.model", "model.safetensors"],
                             ignore_patterns=["onnx/*", "openvino/*"])


class Encoder:
    def __init__(self, settings):
        self.settings = settings
        self.model = None
        self.lock = Lock()

    def load(self):
        with self.lock:
            if self.model is None:
                try:
                    from sentence_transformers import SentenceTransformer

                    self.model = SentenceTransformer(
                        MODEL, revision=REVISION, cache_folder=str(self.settings.model_cache),
                        device="cpu", local_files_only=True, model_kwargs={"use_safetensors": True})
                    if (self.model.get_sentence_embedding_dimension() != DIMENSION
                            or self.model.max_seq_length != MAX_SEQUENCE):
                        raise ValueError("Profil incompatible")
                except Exception as exc:
                    self.model = None
                    raise IngestionError(503, "MODEL_UNAVAILABLE", "Modèle local indisponible.") from exc
            return self.model

    def chunks(self, document_id: UUID, pages):
        tokenizer = self.load().tokenizer
        # La tokenisation et encode utilisent le même tokenizer rapide mutable.
        with self.lock:
            return list(chunk_pages(document_id, pages, tokenizer, self.settings.chunk_tokens,
                                    self.settings.chunk_overlap))

    def encode(self, texts):
        model = self.load()
        try:
            with self.lock:
                vectors = model.encode(texts, batch_size=self.settings.embedding_batch_size,
                                       normalize_embeddings=True, show_progress_bar=False)
            if vectors.shape != (len(texts), DIMENSION) or not np.isfinite(vectors).all():
                raise ValueError("Vecteurs invalides")
            return vectors.tolist()
        except Exception as exc:
            raise IngestionError(503, "EMBEDDING_FAILED", "Échec du calcul des embeddings.") from exc


def chunk_pages(document_id, pages, tokenizer, size, overlap):
    for page, text in pages:
        offsets = tokenizer(text, add_special_tokens=False, return_offsets_mapping=True,
                            verbose=False)["offset_mapping"]
        start = 0
        while start < len(offsets):
            end = min(start + size, len(offsets))
            while end > start:
                passage = text[offsets[start][0]:offsets[end - 1][1]].strip()
                # Le premier mot peut être tokenisé autrement après la coupure.
                if len(tokenizer(passage, add_special_tokens=False)["input_ids"]) <= size:
                    break
                end -= 1
            if end <= start:
                raise IngestionError(422, "TOKEN_LIMIT", "Passage incompatible avec la limite du modèle.")
            if passage:
                yield str(uuid5(document_id, f"{page}:{start}")), page, passage
            if end == len(offsets):
                break
            start = max(start + 1, end - overlap)


if __name__ == "__main__":
    print(prepare_model(Settings()))
