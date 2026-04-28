"""Qdrant-backed long-term memory with BGE-M3 embeddings."""
from __future__ import annotations

import time
import uuid
from pathlib import Path

from qdrant_client import QdrantClient
from qdrant_client.http import models as qm
from sentence_transformers import SentenceTransformer

from ..config import config


class Memory:
    def __init__(self) -> None:
        model_path = Path(config.embedding_model_path)
        if not model_path.exists():
            raise RuntimeError(
                f"Embedding model not found at {model_path}. "
                "Place BGE-M3 files in the models folder."
            )
        self.encoder = SentenceTransformer(str(model_path))
        self.dim = config.embedding_dim
        self.client = QdrantClient(url=config.qdrant_url)
        self.collection = config.qdrant_collection
        self._ensure_collection()

    def _ensure_collection(self) -> None:
        existing = {c.name for c in self.client.get_collections().collections}
        if self.collection in existing:
            return
        self.client.create_collection(
            collection_name=self.collection,
            vectors_config=qm.VectorParams(
                size=self.dim, distance=qm.Distance.COSINE
            ),
        )

    def _embed(self, text: str) -> list[float]:
        vec = self.encoder.encode(text, normalize_embeddings=True)
        return vec.tolist()

    def save(self, text: str, kind: str = "fact", meta: dict | None = None) -> str:
        point_id = str(uuid.uuid4())
        payload = {
            "text": text,
            "kind": kind,
            "ts": time.time(),
            **(meta or {}),
        }
        self.client.upsert(
            collection_name=self.collection,
            points=[
                qm.PointStruct(id=point_id, vector=self._embed(text), payload=payload)
            ],
        )
        return point_id

    def search(self, query: str, limit: int = 5) -> list[str]:
        hits = self.client.query_points(
            collection_name=self.collection,
            query=self._embed(query),
            limit=limit,
        ).points
        return [h.payload.get("text", "") for h in hits if h.payload]

    def forget(self, query: str, limit: int = 1) -> int:
        hits = self.client.query_points(
            collection_name=self.collection,
            query=self._embed(query),
            limit=limit,
        ).points
        if not hits:
            return 0
        ids = [h.id for h in hits]
        self.client.delete(
            collection_name=self.collection,
            points_selector=qm.PointIdsList(points=ids),
        )
        return len(ids)
