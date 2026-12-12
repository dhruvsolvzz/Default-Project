"""Qdrant vector store integration for ingested sources.

Provides a thin wrapper around the Qdrant client for storing and querying
source embeddings.  The wrapper is designed so that a real embedding model
can be swapped in without changing the API (the `embed_text` / `embed_batch`
functions in :mod:`app.ingestion.embedding` are the interchange point).

Endpoints (to be wired up in M5/M6):
- POST /api/v1/sources/{source_id}/index   → upsert vectors into Qdrant
- GET  /api/v1/sources/{source_id}/search   → semantic search over chunks
"""

from typing import Any

import qdrant_client

from app.ingestion.embedding import _DIM, embed_text

#: Default Qdrant host/port as configured by Docker Compose.
QDRANT_HOST = "qdrant"
QDRANT_PORT = 6333
QDRANT_COLLECTION = "knowledge_studio_sources"
DEFAULT_TIMEOUT = 30  # seconds


class QdrantSourceStore:
    """Minimal Qdrant source-store helper.

    Wraps the low-level Qdrant client so that the rest of the codebase
    only needs to call :meth:`upsert_vectors` and
    :meth:`search_vectors`.  Collection creation and vector config are
    handled on first use.
    """

    def __init__(
        self,
        host: str = QDRANT_HOST,
        port: int = QDRANT_PORT,
        collection_name: str = QDRANT_COLLECTION,
        timeout: int = DEFAULT_TIMEOUT,
    ) -> None:
        self.client = qdrant_client.QdrantClient(host=host, port=port, timeout=timeout)
        self.collection_name = collection_name
        self._ensure_collection()

    # ------------------------------------------------------------------
    # Collection lifecycle
    # ------------------------------------------------------------------

    def _ensure_collection(self) -> None:
        """Create the collection if it does not already exist."""
        try:
            self.client.recreate_collection(
                collection_name=self.collection_name,
                vectors_config={"default": {"size": _DIM, "distance": "Cosine"}},
            )
        except Exception:  # noqa: BLE001
            # Collection may already exist; ignore if it is usable.
            try:
                self.client.get_collection(self.collection_name)
            except Exception:  # noqa: BLE001
                # Truly unknown error – re-raise.
                raise

    # ------------------------------------------------------------------
    # Vector operations
    # ------------------------------------------------------------------

    def upsert_vectors(
        self,
        source_id: str,
        chunks: list[dict[str, Any]],
        payload_keys: list[str] | None = None,
    ) -> None:
        """Upsert chunk vectors into Qdrant for *source_id*.

        Each chunk dict is expected to have at least a "text" key.
        The vector for each chunk is computed via :func:`embed_text`.
        Payload fields can be customised via *payload_keys* (default:
        ["source_id", "chunk_index", "char_count"]).
        """
        payload_keys = payload_keys or ["source_id", "chunk_index", "char_count"]

        points = []
        for idx, chunk in enumerate(chunks):
            vector = embed_text(chunk["text"])
            payload = {
                "source_id": source_id,
                "chunk_index": idx,
                "char_count": chunk.get("char_count", 0),
                "text": chunk.get("text", ""),
            }
            if payload_keys:
                payload = {k: payload.get(k) for k in payload_keys}

            points.append(
                {
                    "id": f"{source_id}_{idx}",
                    "vector": vector,
                    "payload": payload,
                }
            )

        if points:
            self.client.upsert(
                collection_name=self.collection_name,
                points=points,
            )

    def search_vectors(
        self,
        query_text: str,
        limit: int = 10,
        filter_dict: dict | None = None,
    ) -> list[dict]:
        """Search Qdrant for the top-*k* vectors similar to *query_text*.

        Returns a list of matching points with their payloads and
        similarity scores.
        """
        query_vector = embed_text(query_text)
        res = self.client.search(
            collection_name=self.collection_name,
            query_vector=query_vector,
            limit=limit,
            filter=filter_dict,
        )
        return [
            {
                "id": point.id,
                "score": point.score,
                "payload": point.payload,
            }
            for point in res
        ]
