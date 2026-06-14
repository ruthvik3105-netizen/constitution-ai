"""
embedder.py — Build the ChromaDB vector store from constitution chunks
----------------------------------------------------------------------
Run this ONCE after preprocessing to build the knowledge base.
After it completes, the vector store is persisted to disk at
data/vectorstore/ and never needs to be rebuilt unless the chunks change.

Usage:
    python core/embedder.py
"""

import json
import time
from pathlib import Path

from sentence_transformers import SentenceTransformer
import chromadb

CHUNKS_PATH = Path("data/processed/constitution_chunks.json")
VECTORSTORE = Path("data/vectorstore")
COLLECTION  = "constitution"
MODEL_NAME  = "sentence-transformers/all-MiniLM-L6-v2"

# ── Load chunks ────────────────────────────────────────────────────────────────
print("Loading chunks…")
chunks = json.loads(CHUNKS_PATH.read_text(encoding="utf-8"))
print(f"  {len(chunks)} chunks loaded")

# ── Load embedding model ───────────────────────────────────────────────────────
print(f"\nLoading embedding model…")
model = SentenceTransformer(MODEL_NAME)
print("  Model ready")

# ── Embed all chunks ───────────────────────────────────────────────────────────
print(f"\nEmbedding {len(chunks)} chunks…")
t0 = time.time()

embeddings = model.encode(
    [c["text"] for c in chunks],
    batch_size=64,
    show_progress_bar=True,
).tolist()

print(f"  Done in {time.time() - t0:.1f}s")

# ── Set up ChromaDB ────────────────────────────────────────────────────────────
print(f"\nInitialising ChromaDB at {VECTORSTORE}…")
VECTORSTORE.mkdir(parents=True, exist_ok=True)
client = chromadb.PersistentClient(path=str(VECTORSTORE))

existing = [c.name for c in client.list_collections()]
if COLLECTION in existing:
    client.delete_collection(COLLECTION)

collection = client.create_collection(
    name=COLLECTION,
    metadata={"hnsw:space": "cosine"},
)

# ── Add chunks in batches ──────────────────────────────────────────────────────
print(f"Adding {len(chunks)} chunks to collection…")
BATCH_SIZE = 100
for i in range(0, len(chunks), BATCH_SIZE):
    batch = chunks[i : i + BATCH_SIZE]
    collection.add(
        ids        = [c["chunk_id"] for c in batch],
        embeddings = embeddings[i : i + BATCH_SIZE],
        documents  = [c["text"] for c in batch],
        metadatas  = [
            {
                "article_number": c["article_number"],
                "title"         : c["title"],
                "part_number"   : c["part_number"],
                "part_name"     : c["part_name"],
            }
            for c in batch
        ],
    )

print(f"\n✅ {collection.count()} chunks stored at {VECTORSTORE}/")