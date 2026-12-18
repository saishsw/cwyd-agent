"""A lightweight zero-dependency retrevial layer"""

import re
from pathlib import Path

DOCS = [Path("docs") / "definitions.md"]
STOP = {"how", "many", "what", "which", "are", "the", "is", "of", "a", "an", "with", "have",
        "has", "there", "in", "do", "does", "patients", "patient", "and", "or", "to", "for"}


def load_chunks() -> list[str]:
    """Indexing/Chunking"""
    chunks = []
    for path in DOCS: # iterates through every file in DOCS
        for part in re.split(r"\n(?=## )", path.read_text()): # splits at newline iff followed by ##
            if part.strip().startswith("## "):
                chunks.append(part.strip()) # a list of complete definitions.
    return chunks


CHUNKS = load_chunks() # Caches the result in memory


def search_docs(query: str, k: int = 3) -> list[str]:
    """Return up to k chunks sharing the most words with the query."""
    words = set(re.findall(r"[a-z0-9]+", query.lower())) - STOP # return a list of unique shared words not in STOP
    stems = {w[:5] for w in words}   # crude stemming: 'diabetic' and 'diabetes' both -> 'diabe'; numbers are fine in a small-doc file
    scored = [(sum(s in c.lower() for s in stems), c) for c in CHUNKS] # sums bools (true when stem is in c.lower()) and returns a tuple, (sum, c)
    scored = [x for x in scored if x[0] > 0]
    scored.sort(key=lambda x: x[0], reverse=True) # sort only by the score x[0]
    return [c for _, c in scored[:k]] # returns only the top-k chunks


if __name__ == "__main__":
    for q in ["How many diabetic patients are over 65?", "BMI above 30", "44054006", "blood type"]:
        print(f"\n### {q}")
        for c in search_docs(q):
            print("  ->", c.splitlines()[0])
