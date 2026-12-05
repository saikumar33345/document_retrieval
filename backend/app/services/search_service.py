from collections import defaultdict
from math import fsum

from ..schemas import SearchResponse, SearchResult
from .preprocessing import query_terms
from .search_index import FIELD_WEIGHTS, SearchIndex

K1 = 1.5
B = 0.75


class EmptyQueryError(ValueError):
    pass


def bm25_term_score(tf: int, length: int, average_length: float, idf: float) -> float:
    if tf <= 0 or average_length <= 0:
        return 0.0
    # Length normalization dampens the effect of term frequency in long fields.
    normalization = K1 * (1 - B + B * length / average_length)
    return idf * (tf * (K1 + 1)) / (tf + normalization)


def rank_documents(index: SearchIndex, query: str) -> SearchResponse:
    terms = query_terms(query)
    if not terms:
        raise EmptyQueryError("Enter at least one searchable term, such as DB or database.")

    contributions: dict[int, list[float]] = defaultdict(list)
    matches: dict[int, dict[str, list[str]]] = defaultdict(dict)
    matched_terms: dict[int, dict[str, None]] = defaultdict(dict)
    for stem, original in terms.items():
        for field, weight in FIELD_WEIGHTS.items():
            field_index = index.fields[field]
            # Each posting supplies both the candidate ID and its term frequency.
            for document_id, tf in field_index.postings.get(stem, {}).items():
                score = bm25_term_score(
                    tf, field_index.lengths[document_id], field_index.average_length, field_index.idf[stem]
                )
                contributions[document_id].append(weight * score)
                matches[document_id].setdefault(field, []).append(original)
                matched_terms[document_id][original] = None

    # Sum accurately so changing the order of the same terms cannot break a tie.
    scores = {document_id: fsum(parts) for document_id, parts in contributions.items()}
    ranked_ids = sorted(
        (document_id for document_id, score in scores.items() if score > 0),
        key=lambda document_id: (-scores[document_id], document_id),
    )
    results = []
    for document_id in ranked_ids:
        document = index.documents[document_id]
        matched_fields = {
            field: matches[document_id][field]
            for field in FIELD_WEIGHTS
            if field in matches[document_id]
        }
        results.append(
            SearchResult(
                id=document.id,
                name=document.name,
                category=document.category,
                description=document.description,
                relevance_score=scores[document_id],
                matched_terms=list(matched_terms[document_id]),
                matched_fields=matched_fields,
                reason=explain_matches(matched_fields),
            )
        )
    return SearchResponse(
        query=query, processed_terms=list(terms), total_results=len(results), results=results
    )


def explain_matches(fields: dict[str, list[str]]) -> str:
    sentences = []
    for field, words in fields.items():
        quoted = ", ".join(f'“{word}”' for word in words)
        verb = "matches" if len(words) == 1 else "match"
        sentences.append(f"{quoted} {verb} the {field}.")
    return " ".join(sentences)
