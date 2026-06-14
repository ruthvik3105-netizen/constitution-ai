"""
retriever.py — Semantic search over the ChromaDB vector store
-------------------------------------------------------------
Loads the persisted vector store and exposes a single function:

    retrieve(query, k=5) -> list[dict]

Each returned dict contains:
    article_number  — e.g. "21"
    title           — e.g. "Protection of life and personal liberty"
    part_number     — e.g. "III"
    part_name       — e.g. "Fundamental Rights"
    text            — full article text
    distance        — cosine distance (lower = more relevant)

Usage (standalone test):
    python core/retriever.py
"""

from pathlib import Path
from sentence_transformers import SentenceTransformer
import chromadb

VECTORSTORE = Path("data/vectorstore")
COLLECTION  = "constitution"
MODEL_NAME  = "sentence-transformers/all-MiniLM-L6-v2"

# Default number of chunks to retrieve when k is not specified.
# 5 gives the LLM enough context to reason across related articles
# without flooding the prompt with irrelevant ones.
DEFAULT_K = 5

# ── Load model and collection once at import time ──────────────────────────────
# Both are cached after the first load, so retriever.py is fast on every call.
_model      = SentenceTransformer(MODEL_NAME)
_client     = chromadb.PersistentClient(path=str(VECTORSTORE))
_collection = _client.get_collection(COLLECTION)


def retrieve(query: str, k: int = DEFAULT_K) -> list[dict]:
    """
    Embed the query and return the top-k most relevant article chunks.

    Args:
        query : Natural language question or situation description
        k     : Number of chunks to return (default: DEFAULT_K)

    Returns:
        List of dicts, sorted by relevance (most relevant first).
    """
    query_vector = _model.encode([query]).tolist()

    results = _collection.query(
        query_embeddings = query_vector,
        n_results        = k,
        include          = ["metadatas", "documents", "distances"],
    )

    chunks = []
    for meta, doc, dist in zip(
        results["metadatas"][0],
        results["documents"][0],
        results["distances"][0],
    ):
        chunks.append({
            "article_number": meta["article_number"],
            "title"         : meta["title"],
            "part_number"   : meta["part_number"],
            "part_name"     : meta["part_name"],
            "text"          : doc,
            "distance"      : round(dist, 4),
        })

    return chunks


# ── Standalone test ────────────────────────────────────────────────────────────
if __name__ == "__main__":
    test_queries = [
        "Can police arrest me without a warrant?",
        "My employer has not paid my wages for two months.",
        "I was denied admission to a government college because of my caste.",
    ]

    for query in test_queries:
        print(f"\nQuery : {query}")
        print("-" * 60)
        results = retrieve(query, k=3)
        for r in results:
            print(f"  Art {r['article_number']:>6}  dist={r['distance']}  {r['title']}")