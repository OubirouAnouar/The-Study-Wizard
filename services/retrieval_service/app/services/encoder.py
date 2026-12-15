from threading import Lock

import numpy as np
from fastapi import HTTPException
from huggingface_hub import snapshot_download

from ..core.config import MODEL, REVISION


class Encoder:
    def __init__(self, settings):
        self.cache = str(settings.model_cache)
        self.model = None
        self.lock = Lock()

    def encode(self, question):
        try:
            with self.lock:
                if self.model is None:
                    from sentence_transformers import SentenceTransformer

                    snapshot = snapshot_download(MODEL, revision=REVISION, cache_dir=self.cache, local_files_only=True)
                    model = SentenceTransformer(snapshot,
                                                device="cpu", local_files_only=True,
                                                model_kwargs={"use_safetensors": True})
                    if model.max_seq_length != 128 or model.get_sentence_embedding_dimension() != 384:
                        raise ValueError("Profil incompatible")
                    self.model = model
                vector = self.model.encode(question, normalize_embeddings=True, show_progress_bar=False)
            if vector.shape != (384,) or not np.isfinite(vector).all():
                raise ValueError("Vecteur invalide")
            return vector.tolist()
        except Exception as exc:
            raise HTTPException(503, "Encodage de la question indisponible.") from exc
