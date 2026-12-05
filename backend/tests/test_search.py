from collections import Counter
from math import log1p

import pytest

from app.models import Document
from app.services.preprocessing import document_terms, query_terms
from app.services.search_index import FIELD_WEIGHTS, build_index
from app.services.search_service import bm25_term_score, rank_documents


def document(document_id, *, name="the", category="the", description="the", content="the"):
    return Document(id=document_id, name=name, category=category, description=description, content=content)


def test_bm25_hand_calculation():
    index = build_index([document(1, name="Mars mars"), document(2, name="Venus")])
    result = rank_documents(index, "Mars").results[0]
    expected = 4 * log1p(1) * 5 / (2 + 1.5 * (0.25 + 0.75 * 2 / 1.5))
    assert result.id == 1
    assert result.relevance_score == pytest.approx(expected)
    assert result.matched_fields == {"name": ["Mars"]}
    assert result.reason == "“Mars” matches the name."


def test_title_weight_and_candidate_union():
    collection = [
        document(1, name="Database", content="Guide"),
        document(2, name="Guide", content="Database"),
        document(3, name="Logging", description="PostgreSQL"),
        document(4, name="Rendering"),
    ]
    index = build_index(collection)
    assert index.fields["name"].postings["databas"] == {1: 1}
    assert index.fields["content"].postings["databas"] == {2: 1}
    results = rank_documents(index, "database PostgreSQL").results
    assert {item.id for item in results} == {1, 2, 3}
    scores = {item.id: item.relevance_score for item in results}
    assert scores[1] > scores[2]


def test_idf_and_lengths_use_each_field_and_the_whole_collection():
    index = build_index([
        document(1, name="Database", content="database database"),
        document(2, name="Notes", content="database"),
        document(3, name="Recipes"),
    ])
    assert index.fields["name"].idf["databas"] == pytest.approx(log1p(2.5 / 1.5))
    assert index.fields["content"].idf["databas"] == pytest.approx(log1p(1.5 / 2.5))
    assert index.fields["content"].average_length == 1
    assert index.fields["content"].lengths == {1: 2, 2: 1, 3: 0}


def test_multiple_terms_stemming_and_repetition():
    index = build_index([document(1, name="Database design", description="Designing databases")])
    result = rank_documents(index, "Designing DATABASES").results[0]
    repeated = rank_documents(index, "Designing DATABASES design database").results[0]
    assert result.relevance_score == repeated.relevance_score
    assert result.matched_terms == ["Designing", "DATABASES"]
    assert result.matched_fields == {
        "name": ["Designing", "DATABASES"],
        "description": ["Designing", "DATABASES"],
    }


def test_empty_index_and_unmatched_query():
    assert rank_documents(build_index([]), "AI").results == []
    assert rank_documents(build_index([document(1, name="Network")]), "mars").total_results == 0
    assert bm25_term_score(1, 1, 0, 0.8) == 0
    assert bm25_term_score(0, 1, 1, 0.8) == 0
    with pytest.raises(ValueError, match="searchable term"):
        rank_documents(build_index([]), "where can I")


def test_ties_are_sorted_by_id():
    index = build_index([document(7, content="Mars"), document(3, content="Mars")])
    assert [result.id for result in rank_documents(index, "Mars").results] == [3, 7]


def test_query_term_order_does_not_break_a_tie():
    index = build_index([
        document(1, name="alpha beta gamma gamma gamma gamma gamma gamma"),
        document(2, name="alpha alpha alpha alpha alpha alpha beta gamma"),
    ])
    for query in ("alpha beta gamma", "gamma beta alpha"):
        results = rank_documents(index, query).results
        assert [result.id for result in results] == [1, 2]
        assert results[0].relevance_score == results[1].relevance_score
        assert results[0].matched_terms == query.split()


def test_rebuilding_does_not_mutate_previous_snapshot():
    original = document(1, name="Database")
    first = build_index([original])
    original.name = "Frontend"
    second = build_index([original])
    assert rank_documents(first, "database").results[0].name == "Database"
    assert rank_documents(second, "database").results == []
    assert rank_documents(second, "frontend").results[0].name == "Frontend"


@pytest.mark.parametrize("query", ["database design", "optimize SQL", "database database", "React"])
def test_optimized_ranker_matches_reference_scan(query):
    collection = [
        document(9, name="Database Design", category="Database", content="Design relational databases."),
        document(4, name="SQL optimization", category="Database", description="Optimize SQL queries."),
        document(6, name="React design", category="Frontend", content="React React React and SQL."),
        document(8, name="Logging", content="Track failures and metrics."),
    ]
    expected = scan_every_document(collection, query)
    actual = rank_documents(build_index(collection), query).results
    assert [match.id for match in actual] == [document_id for document_id, _ in expected]
    assert [match.relevance_score for match in actual] == pytest.approx([score for _, score in expected])


def scan_every_document(collection, query):
    """An intentionally straightforward BM25 baseline for comparing rankings."""
    terms = query_terms(query)
    scores = {record.id: 0.0 for record in collection}
    for field, weight in FIELD_WEIGHTS.items():
        counts = [Counter(document_terms(getattr(record, field))) for record in collection]
        lengths = [sum(counter.values()) for counter in counts]
        average_length = sum(lengths) / len(collection)
        for record, counter, length in zip(collection, counts, lengths):
            field_score = 0.0
            for term in terms:
                tf = counter[term]
                if tf and average_length:
                    df = sum(term in other for other in counts)
                    idf = log1p((len(collection) - df + 0.5) / (df + 0.5))
                    field_score += idf * tf * 2.5 / (tf + 1.5 * (0.25 + 0.75 * length / average_length))
            scores[record.id] += weight * field_score
    return sorted(
        ((document_id, score) for document_id, score in scores.items() if score > 0),
        key=lambda match: (-match[1], match[0]),
    )
