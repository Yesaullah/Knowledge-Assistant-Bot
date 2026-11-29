"""Shared Chroma settings and ranked passage retrieval for Part A."""

import os
from functools import cache

import chromadb
from chromadb.api.models.Collection import Collection
from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction

from server.config import CONFIG, TOP_K

E5_DOCUMENT_PREFIX = "passage: "
E5_QUERY_PREFIX = "query: "
DISTANCE = "cosine"


@cache
def embedding_function() -> SentenceTransformerEmbeddingFunction:
    """Use the starter's CPU E5 embedding function for passages and queries."""
    os.environ.setdefault("TQDM_DISABLE", "1")
    if CONFIG["embedding_model_path"]:
        return SentenceTransformerEmbeddingFunction(model_name=CONFIG["embedding_model_path"])
    return SentenceTransformerEmbeddingFunction(
        model_name=CONFIG["embedding_model"], revision=CONFIG["embedding_revision"]
    )


def open_collection(name: str) -> Collection:
    """Open a built collection without rebuilding it."""
    client = chromadb.PersistentClient(path=str(CONFIG["chroma_path"]))
    return client.get_collection(name, embedding_function=embedding_function())


def ranked_passages(collection: Collection, question: str, top_k: int = TOP_K) -> list[dict]:
    """Return ranked stored text and metadata, with the E5 prefix removed."""
    result = collection.query(query_texts=[E5_QUERY_PREFIX + question], n_results=top_k)
    return [
        {
            "rank": rank,
            "id": record_id,
            "source": metadata["source"],
            "heading": metadata.get("heading"),
            "distance": distance,
            "text": text.removeprefix(E5_DOCUMENT_PREFIX),
        }
        for rank, (record_id, metadata, distance, text) in enumerate(
            zip(result["ids"][0], result["metadatas"][0], result["distances"][0], result["documents"][0]), 1
        )
    ]
