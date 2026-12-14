
from functools import lru_cache

import numpy as np
from fastembed import TextEmbedding


EMBEDDING_MODEL_NAME = "BAAI/bge-small-en-v1.5"
EMBEDDING_DIMENSION = 384
EMBEDDING_ID = f"fastembed:{EMBEDDING_MODEL_NAME}"


@lru_cache(maxsize=1)
def _load_model():
    return TextEmbedding(
        model_name=EMBEDDING_MODEL_NAME
    )


class Embedder:

    def embed(self, text):
        vectors = self.embed_many([text])
        return vectors[0]

    def embed_many(self, texts):

        if not texts:
            return np.empty(
                (0, EMBEDDING_DIMENSION),
                dtype=np.float32
            )

        if any(
            not isinstance(text, str) or not text.strip()
            for text in texts
        ):
            raise ValueError(
                "Embedding input must contain non-empty text."
            )

        vectors = list(
            _load_model().embed(
                texts,
                batch_size=32
            )
        )

        return np.asarray(
            vectors,
            dtype=np.float32
        )
