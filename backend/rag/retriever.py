from __future__ import annotations

import re
from rank_bm25 import BM25Okapi

from backend.models.pack import LoadedPack, SourceClause


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9\u0900-\u097f]+", text.lower())


class PackRetriever:
    """Strictly pack-scoped BM25 retriever — never leaks outside the active approved pack."""

    def __init__(self, pack: LoadedPack) -> None:
        self.pack = pack
        self.clauses: list[SourceClause] = list(pack.clauses.values())
        self.corpus = [
            _tokenize(f"{c.source_id} {c.title} {c.verbatim_text}")
            for c in self.clauses
        ]
        self.bm25 = BM25Okapi(self.corpus) if self.corpus else None

    def search(self, query: str, top_k: int = 3) -> list[dict[str, object]]:
        if not self.bm25 or not query.strip():
            return []
        tokens = _tokenize(query)
        scores = self.bm25.get_scores(tokens)
        ranked = sorted(
            enumerate(scores), key=lambda pair: pair[1], reverse=True
        )[:top_k]
        results = []
        for idx, score in ranked:
            if score <= 0:
                continue
            clause = self.clauses[idx]
            results.append(
                {
                    "source_id": clause.source_id,
                    "title": clause.title,
                    "doc_title": clause.doc_title,
                    "verbatim_text": clause.verbatim_text,
                    "content_hash": clause.content_hash,
                    "score": round(float(score), 3),
                }
            )
        return results
