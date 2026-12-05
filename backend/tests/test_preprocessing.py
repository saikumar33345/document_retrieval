import pytest

from app.services.preprocessing import document_terms, query_terms


def test_english_preprocessing():
    phrase = "Where can I find information about designing and optimizing DATABASES?"
    assert document_terms(phrase) == ["design", "optim", "databas"]
    assert query_terms(phrase) == {
        "design": "designing",
        "optim": "optimizing",
        "databas": "DATABASES",
    }


def test_term_frequency_and_query_deduplication():
    phrase = "React react REACT; designs designing."
    assert document_terms(phrase) == ["react", "react", "react", "design", "design"]
    assert query_terms(phrase) == {"react": "React", "design": "designs"}


def test_short_technical_tokens_and_word_boundaries():
    assert document_terms("AI, DB/OS (C++), C#, and SQL_JOIN.") == [
        "ai", "db", "os", "c++", "c#", "sql_join",
    ]
    assert document_terms("HTTP-API") == ["http", "api"]


def test_document_is_searchable():
    assert query_terms("document documents") == {"document": "document"}


@pytest.mark.parametrize("phrase", ["", " \t\n ", "please tell me about the", "...?!", "x"])
def test_empty_processed_query(phrase):
    assert query_terms(phrase) == {}
