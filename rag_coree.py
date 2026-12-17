"""
rag_core.py — Harry Potter RAG Backend
Bridge between the notebook pipeline and the Streamlit UI (app.py).
"""

import os

# Avoid OpenBLAS memory-allocation failures on low-RAM Windows machines
for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import json
import pickle
import time
import warnings
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
from dotenv import load_dotenv
from google import genai
from google.genai import types
from sentence_transformers import CrossEncoder, SentenceTransformer

warnings.filterwarnings("ignore")

BASE_DIR = Path(__file__).parent.resolve()
load_dotenv(BASE_DIR / ".env")

PDF_DIR = BASE_DIR / "pdf"
VECTOR_DIR = BASE_DIR / "data" / "vector_store"
NUMPY_STORE_FILE = VECTOR_DIR / "numpy_store.npz"
MODEL_DIR = BASE_DIR / "models"
CHUNKS_FILE = BASE_DIR / "data" / "chunks.pkl"
META_FILE = BASE_DIR / "data" / "metadata.json"

BOOK_NAMES = {
    1: "HP1: Sorcerer's Stone",
    2: "HP2: Chamber of Secrets",
    3: "HP3: Prisoner of Azkaban",
    4: "HP4: Goblet of Fire",
    5: "HP5: Order of the Phoenix",
    6: "HP6: Half-Blood Prince",
    7: "HP7: Deathly Hallows",
}

GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

SYSTEM_PROMPT = """You are a knowledgeable Harry Potter book expert. Answer the question using ONLY the supplied book passages.

STYLE:
- Write in clear, flowing prose, like a concise encyclopedia summary: one short paragraph, or two if the question really needs it.
- Start directly with the answer. Do not say "According to the passages".
- Do not use bullet points, headings, bold text, tables, or a Sources section.
- Do not put passage numbers or citations in the text; the interface shows the sources separately.

RULES:
- Use only the supplied passages. Never use outside knowledge and never invent facts.
- If the passages do not contain enough information, say so in one short sentence, then share only what the passages do support.
- Do not treat a passage as evidence merely because it mentions the same character or object.
- Prefer paraphrase. Quote directly only when the exact wording appears in the passage."""

_embedding_model: Optional[SentenceTransformer] = None
_cross_encoder: Optional[CrossEncoder] = None
_store_backend: Optional[str] = None
_chroma_collection: Any = None
_numpy_store: Optional[Dict[str, Any]] = None
_llm_client: Optional[genai.Client] = None
_chunks: Optional[List[Dict[str, Any]]] = None


def has_local_index() -> bool:
    """True when either a NumPy fallback store or a ChromaDB store is present."""
    has_chroma = VECTOR_DIR.exists() and any(VECTOR_DIR.iterdir())
    return CHUNKS_FILE.exists() and (NUMPY_STORE_FILE.exists() or has_chroma)


def _load_numpy_store() -> Dict[str, Any]:
    data = np.load(NUMPY_STORE_FILE, allow_pickle=True)
    embs = data["embs"].astype(np.float32)
    if embs.size > 0:
        norms = np.linalg.norm(embs, axis=1, keepdims=True) + 1e-12
        embs = embs / norms
    return {
        "ids": data["ids"].tolist(),
        "docs": data["docs"].tolist(),
        "metas": data["metas"].tolist(),
        "embs": embs,
    }


def _load_resources() -> None:
    """Load models, vector index, chunks, and Gemini client once per process."""
    global _embedding_model, _cross_encoder, _store_backend
    global _chroma_collection, _numpy_store, _llm_client, _chunks

    if _embedding_model is not None:
        return

    api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if not api_key:
        raise EnvironmentError("GEMINI_API_KEY not found in environment or .env")

    model_path = MODEL_DIR / "embedding_model"
    if model_path.exists():
        _embedding_model = SentenceTransformer(str(model_path))
    else:
        _embedding_model = SentenceTransformer("all-mpnet-base-v2")

    _cross_encoder = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2", max_length=512)

    if NUMPY_STORE_FILE.exists():
        _numpy_store = _load_numpy_store()
        _store_backend = "numpy"
    else:
        import chromadb

        client = chromadb.PersistentClient(path=str(VECTOR_DIR))
        _chroma_collection = client.get_collection("harry_potter_rag")
        _store_backend = "chroma"

    _llm_client = genai.Client(api_key=api_key)

    if CHUNKS_FILE.exists():
        with open(CHUNKS_FILE, "rb") as f:
            _chunks = pickle.load(f)


def _embed(text: str) -> np.ndarray:
    vec = _embedding_model.encode([text], convert_to_numpy=True, normalize_embeddings=True)
    return vec[0].astype(np.float32)


def _retrieve_numpy(query_vec: np.ndarray, top_k: int, book_filter: Optional[int]) -> List[Dict]:
    assert _numpy_store is not None
    embs = _numpy_store["embs"]
    docs = _numpy_store["docs"]
    metas = _numpy_store["metas"]
    if embs.size == 0:
        return []

    q = query_vec / (np.linalg.norm(query_vec) + 1e-12)
    scores = embs @ q

    indices = [
        i for i, m in enumerate(metas)
        if book_filter is None or str(m.get("book_num")) == str(book_filter)
    ]
    if not indices:
        return []

    idx_arr = np.array(indices)
    top_local = np.argsort(scores[idx_arr])[::-1][:top_k]
    return [
        {
            "text": docs[int(idx_arr[pos])],
            "metadata": metas[int(idx_arr[pos])],
            "score": round(float(scores[int(idx_arr[pos])]), 4),
        }
        for pos in top_local
    ]


def _retrieve(query: str, top_k: int = 40, book_filter: Optional[int] = None) -> List[Dict]:
    query_vec = _embed(query)
    if _store_backend == "numpy":
        return _retrieve_numpy(query_vec, top_k=top_k, book_filter=book_filter)

    kwargs: Dict[str, Any] = {
        "query_embeddings": [query_vec.tolist()],
        "n_results": top_k,
        "include": ["documents", "metadatas", "distances"],
    }
    if book_filter:
        kwargs["where"] = {"book_num": str(book_filter)}

    res = _chroma_collection.query(**kwargs)
    return [
        {
            "text": doc,
            "metadata": meta,
            "score": round(1 - dist, 4),
        }
        for doc, meta, dist in zip(
            res["documents"][0],
            res["metadatas"][0],
            res["distances"][0],
        )
    ]


def _rerank(query: str, candidates: List[Dict], top_k: int = 5, batch_size: int = 32) -> List[Dict]:
    if not candidates:
        return []
    scores = _cross_encoder.predict(
        [(query, c["text"]) for c in candidates],
        batch_size=batch_size,
        show_progress_bar=False,
    )
    for c, s in zip(candidates, scores):
        c["rerank_score"] = float(s)
    return sorted(candidates, key=lambda x: x["rerank_score"], reverse=True)[:top_k]


def _build_context(chunks_list: List[Dict]) -> str:
    return "\n\n".join(
        f"[Passage {i} — {c['metadata'].get('book_name', '?')}, "
        f"Page {c['metadata'].get('page', '?')}]\n{c['text']}"
        for i, c in enumerate(chunks_list, 1)
    )


def ask(
    question: str,
    retrieve_k: int = 40,
    final_k: int = 5,
    book: Optional[int] = None,
) -> Dict[str, Any]:
    """Main entry point for the Streamlit UI."""
    t0 = time.perf_counter()
    _load_resources()

    candidates = _retrieve(question, top_k=retrieve_k, book_filter=book)
    reranked = _rerank(question, candidates, top_k=final_k)
    context = _build_context(reranked)

    response = _llm_client.models.generate_content(
        model=GEMINI_MODEL,
        contents=f"Book passages:\n{context}\n\nQuestion: {question}",
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            temperature=0.2,
            max_output_tokens=2048,  # Gemini "thinking" tokens count toward this limit
        ),
    )
    elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)

    return {
        "answer": response.text or "The model returned no text (the response may have been blocked).",
        "latency_ms": elapsed_ms,
        "sources": [
            {
                "book": c["metadata"].get("book_name", "?"),
                "page": c["metadata"].get("page", "?"),
                "rerank_score": round(c["rerank_score"], 4),
            }
            for c in reranked
        ],
    }


if __name__ == "__main__":
    out = ask("Who gave Harry the Invisibility Cloak?")
    print("Latency (ms):", out["latency_ms"])
    print("Answer:", out["answer"])
    print("Sources:", out["sources"])