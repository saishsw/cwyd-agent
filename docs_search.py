"""A lightweight zero-dependency retrevial layer"""

import re
from pathlib import Path
import numpy as np
from llm import embed

DOCS = [Path("docs") / "definitions.md"]
STOP = {"how", "many", "what", "which", "are", "the", "is", "of", "a", "an", "with", "have",
        "has", "there", "in", "do", "does", "patients", "patient", "and", "or", "to", "for"}
RRF_K = 60 
_chunk_vecs = None 


def load_chunks() -> list[str]:
    chunks = []
    for path in DOCS: # iterates through every file in DOCS
        for part in re.split(r"\n(?=## )", path.read_text()): # splits at newline iff followed by ##
            if part.strip().startswith("## "):
                chunks.append(part.strip()) # a list of complete definitions.
    return chunks


CHUNKS = load_chunks() # Caches the result in memory

def keyword_rank(query: str) -> list[int]:
    words = set(re.findall(r"[a-z0-9]+", query.lower())) - STOP # return a list of unique shared words not in STOP
    stems = {w[:5] for w in words} # crude stemming: 'diabetic' and 'diabetes' both -> 'diabe'; numbers are fine in a small-doc file
    scores = [sum(s in c.lower() for s in stems) for c in CHUNKS] # sums bools (true when stem is in c.lower()) and returns a tuple, (sum, c)
    hits = [i for i, s in enumerate(scores) if s > 0]
    return sorted(hits, key=lambda i: scores[i], reverse=True) # returns indexs ranked because thats what RRF uses

def semantic_rank(query: str) -> list[int]:
    global _chunk_vecs
    if _chunk_vecs is None:                                   # embed chunks once, only when first needed
        _chunk_vecs = embed(CHUNKS, "RETRIEVAL_DOCUMENT")     # shape (n_chunks, 3072), one row per chunk
    q = embed([query], "RETRIEVAL_QUERY")[0]                  # shape (3072,) a flat 1D vector, embed returns a matrix so [0] takes the single row
    sims = _chunk_vecs @ q / (np.linalg.norm(_chunk_vecs, axis=1) * np.linalg.norm(q))   # (q dot c)/ ||q||||c||
    return [int(i) for i in np.argsort(-sims)]                # argsort ascending, so negate for best first

def rrf(rankings: list[list[int]]) -> dict[int, float]:
    scores = {}
    for ranking in rankings:
        for rank, i in enumerate(ranking, start=1):
            scores[i] = scores.get(i, 0.0) + 1 / (RRF_K + rank)
    return scores

def search_docs(query: str, k: int = 3, mode: str = "hybrid") -> list[str]:
    rankings = []
    if mode in ("keyword", "hybrid"):
        rankings.append(keyword_rank(query))
    if mode in ("semantic", "hybrid"):
        try:
            rankings.append(semantic_rank(query))
        except Exception as e:                                # e.g. embedding quota: degrade, don't crash
            print(f"[docs_search] semantic search failed ({e}); using keyword only")
    scores = rrf(rankings)
    top = sorted(scores, key=scores.get, reverse=True)[:k]
    return [CHUNKS[i] for i in top]

if __name__ == "__main__":
    for q in ["How many diabetic patients are over 65?", "BMI above 30", "44054006", "blood type"]:
        print(f"\n### {q}")
        for c in search_docs(q):
            print("  ->", c.splitlines()[0])
