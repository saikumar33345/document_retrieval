from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from math import log1p

import psycopg2
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.engine import URL
from sqlalchemy.exc import IntegrityError, OperationalError

from app.main import create_app
from app.models import CATEGORY_LENGTH, CONTENT_LENGTH, DESCRIPTION_LENGTH, NAME_LENGTH
from app.routes import documents

FRONTEND_ORIGIN = "http://127.0.0.1:5173"


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("FRONTEND_ORIGINS", FRONTEND_ORIGIN)
    engine = create_engine(URL.create("sqlite", database=str(tmp_path / "test.db")))
    try:
        with TestClient(create_app(engine)) as test_client:
            yield test_client
    finally:
        engine.dispose()


@pytest.fixture
def sample():
    return {
        "name": "Database Design",
        "category": "Database",
        "description": "Designing relational databases.",
        "content": "A relational schema connects borrowers and books. A DB enforces the constraints.",
    }


def keyword(client, query, expected_status=200):
    response = client.get("/documents/search", params={"q": query})
    assert response.status_code == expected_status, response.text
    return response.json()


def test_crud_updates_index(client, sample):
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/documents").json() == []
    assert keyword(client, "database")["total_results"] == 0

    content = f"  {sample['content']}\n"
    created = client.post("/documents", json={**sample, "content": content})
    assert created.status_code == 201, created.text
    document = created.json()
    url = f"/documents/{document['id']}"
    assert client.get(url).json() == document
    assert document["content"] == content
    assert document["created_at"].endswith("Z")
    assert document["created_at"] == document["updated_at"]
    summary = client.get("/documents").json()[0]
    assert summary["id"] == document["id"]
    assert "content" not in summary
    assert keyword(client, "database")["results"][0]["id"] == document["id"]

    update = {field: "React components" for field in sample}
    changed = client.put(url, json=update)
    assert changed.status_code == 200
    assert changed.json()["name"] == "React components"
    assert changed.json()["created_at"] == document["created_at"]
    assert datetime.fromisoformat(changed.json()["updated_at"]) > datetime.fromisoformat(document["updated_at"])
    assert keyword(client, "database")["total_results"] == 0
    assert keyword(client, "React")["results"][0]["name"] == "React components"

    deleted = client.delete(url)
    assert deleted.status_code == 204
    assert deleted.content == b""
    assert client.get(url).status_code == 404
    assert client.put(url, json=sample).status_code == 404
    assert client.delete(url).status_code == 404
    assert keyword(client, "React")["total_results"] == 0


def test_case_insensitive_duplicate_and_rollback(client, sample):
    first = client.post("/documents", json=sample).json()
    assert client.post("/documents", json=sample).status_code == 409
    assert client.post("/documents", json={**sample, "name": "  DATABASE DESIGN  "}).status_code == 409
    second = client.post("/documents", json={**sample, "name": "Other"}).json()
    assert client.put(f"/documents/{second['id']}", json=sample).status_code == 409
    assert client.get(f"/documents/{second['id']}").json()["name"] == "Other"
    assert keyword(client, "Other")["results"][0]["id"] == second["id"]
    assert client.get(f"/documents/{first['id']}").json()["name"] == sample["name"]


@pytest.mark.parametrize("field, limit", [
    ("name", NAME_LENGTH), ("category", CATEGORY_LENGTH),
    ("description", DESCRIPTION_LENGTH), ("content", CONTENT_LENGTH),
])
def test_invalid_document_fields(client, sample, field, limit):
    missing = {key: value for key, value in sample.items() if key != field}
    invalid_bodies = [
        missing,
        *({**sample, field: value} for value in (None, "", " \n\t ", 123, "x\x00y", "a" * (limit + 1))),
    ]
    for body in invalid_bodies:
        response = client.post("/documents", json=body)
        assert response.status_code == 422, response.text
        error = response.json()["detail"]["errors"][0]
        assert error["field"] == f"body.{field}"
        assert set(error) == {"field", "message"}


def test_malformed_json_and_invalid_body(client):
    assert client.post("/documents", content="{", headers={"Content-Type": "application/json"}).status_code == 422
    assert client.post("/documents", json=["not", "an", "object"]).status_code == 422
    assert client.post("/documents/query", json={"q": "database"}).status_code == 422
    assert client.post("/documents/query", json={"query": None}).status_code == 422


@pytest.mark.parametrize("document_id", ["not-an-int", "0", "-1", "2147483648"])
def test_invalid_id(client, document_id):
    assert client.get(f"/documents/{document_id}").status_code == 422


@pytest.mark.parametrize("query", ["", "  ", "where can I", "?!?!", "x", "a" * 501])
def test_invalid_queries_in_both_modes(client, query):
    get_detail = keyword(client, query, 422)["detail"]
    response = client.post("/documents/query", json={"query": query})
    assert response.status_code == 422
    post_detail = response.json()["detail"]
    if len(query) <= 500:
        assert get_detail == post_detail
        assert "searchable term" in get_detail
    else:
        assert get_detail["errors"][0]["field"] == "query.q"
        assert post_detail["errors"][0]["field"] == "body.query"


def test_both_search_modes_return_actual_matches(client, sample):
    created = client.post("/documents", json=sample).json()
    term_results = keyword(client, "database design")
    question = client.post("/documents/query", json={"query": "Where can I find databases and designing?"})
    assert question.status_code == 200
    assert question.json()["processed_terms"] == term_results["processed_terms"]
    match = question.json()["results"][0]
    assert match["id"] == created["id"]
    assert match["relevance_score"] == term_results["results"][0]["relevance_score"]
    assert match["matched_terms"] == ["databases", "designing"]
    assert match["matched_fields"]["name"] == ["databases", "designing"]
    assert keyword(client, "DB")["total_results"] == 1
    assert keyword(client, "quantum astronomy")["results"] == []


def test_search_variants_and_short_technical_terms(client, sample):
    client.post("/documents", json=sample)
    client.post("/documents", json={**sample, "name": "Development Notes", "content": "AI, OS, C++, C#."})

    exact = keyword(client, "database")
    assert exact["total_results"] == 2
    scores = [(match["id"], match["relevance_score"]) for match in exact["results"]]
    for query in ("DATABASE", "  database  ", "database database"):
        results = keyword(client, query)["results"]
        assert [(match["id"], match["relevance_score"]) for match in results] == scores

    for query in ("AI", "OS", "(C++)", "C#"):
        response = keyword(client, query)
        assert response["total_results"] == 1
        assert response["results"][0]["name"] == "Development Notes"
    assert keyword(client, "DB")["total_results"] == 1


def test_statistics_after_create_update_and_delete(client, sample):
    baseline = client.post("/documents", json={**sample, "content": "quartz"}).json()
    baseline_id = baseline["id"]
    added = client.post("/documents", json={**sample, "name": "Minerals", "content": "zircon zircon"}).json()
    added_id = added["id"]

    created_index = client.app.state.search_index
    content = created_index.fields["content"]
    assert len(created_index.documents) == 2
    assert content.lengths == {baseline_id: 1, added_id: 2}
    assert content.average_length == 1.5
    assert content.postings["zircon"] == {added_id: 2}
    assert content.idf["zircon"] == pytest.approx(log1p(1))
    assert keyword(client, "zircon")["results"][0]["id"] == added_id

    url = f"/documents/{added_id}"
    response = client.put(url, json={**sample, "name": added["name"], "content": "quartz cinnabar"})
    assert response.status_code == 200
    changed_content = client.app.state.search_index.fields["content"]
    assert changed_content.postings["quartz"] == {baseline_id: 1, added_id: 1}
    assert changed_content.idf["quartz"] == pytest.approx(log1p(0.5 / 2.5))
    assert "zircon" not in changed_content.postings
    assert keyword(client, "zircon")["results"] == []
    assert keyword(client, "cinnabar")["results"][0]["id"] == added_id

    assert client.delete(url).status_code == 204
    final_index = client.app.state.search_index
    assert list(final_index.documents) == [baseline_id]
    content = final_index.fields["content"]
    assert content.lengths == {baseline_id: 1}
    assert content.average_length == 1
    assert content.idf["quartz"] == pytest.approx(log1p(0.5 / 1.5))
    assert keyword(client, "cinnabar")["results"] == []


def test_failed_index_rebuild_marks_search_unavailable_after_commit(client, sample, monkeypatch):
    client.post("/documents", json=sample)

    def fail_rebuild(_):
        raise RuntimeError("simulated build failure")

    with monkeypatch.context() as mock:
        mock.setattr(documents, "build_index", fail_rebuild)
        response = client.post("/documents", json={**sample, "name": "Committed update"})
        assert response.status_code == 503
        detail = response.json()["detail"]
        assert detail["code"] == "mutation_committed_index_unavailable"
        assert client.get(f"/documents/{detail['document_id']}").json()["name"] == "Committed update"
        assert client.get("/health").status_code == 503
        keyword(client, "database", 503)

    response = client.put(f"/documents/{detail['document_id']}", json={**sample, "name": "Recovered"})
    assert response.status_code == 200
    assert client.get("/health").status_code == 200
    assert keyword(client, "Recovered")["total_results"] == 1


def test_database_failure_rolls_back_and_preserves_index(client, sample):
    session_factory = client.app.state.sessions
    original = client.post("/documents", json=sample).json()

    def fail_after_flush(_session, _flush_context):
        raise OperationalError(None, None, OSError("simulated database failure"))

    event.listen(session_factory, "after_flush", fail_after_flush)
    try:
        response = client.put(f"/documents/{original['id']}", json={**sample, "name": "Did not commit"})
        assert response.status_code == 503
        assert response.json()["detail"] == "Database temporarily unavailable."
    finally:
        event.remove(session_factory, "after_flush", fail_after_flush)

    assert client.get(f"/documents/{original['id']}").json()["name"] == sample["name"]
    assert keyword(client, "commit")["total_results"] == 0
    assert keyword(client, "database")["total_results"] == 1


def test_postgresql_connection_failure():
    def unavailable():
        raise psycopg2.OperationalError("controlled connection failure")

    engine = create_engine("postgresql+psycopg2://", creator=unavailable)
    try:
        with TestClient(create_app(engine)) as client:
            response = client.get("/health")
            assert response.status_code == 503
            assert response.json() == {"detail": "Database temporarily unavailable."}
            assert client.get("/documents").status_code == 503
            assert keyword(client, "database", 503)["detail"].startswith("Search temporarily unavailable.")
    finally:
        engine.dispose()


def test_unexpected_database_constraint_has_generic_message(client, sample):
    def fail_after_flush(_session, _flush_context):
        raise IntegrityError("INSERT private SQL", None, ValueError("controlled constraint failure"))

    sessions = client.app.state.sessions
    event.listen(sessions, "after_flush", fail_after_flush)
    try:
        response = client.post("/documents", json=sample)
    finally:
        event.remove(sessions, "after_flush", fail_after_flush)
    assert response.status_code == 500
    assert response.json() == {"detail": "Database operation failed."}
    assert client.get("/documents").json() == []


def test_unexpected_search_error_is_readable_by_frontend(client, monkeypatch):
    def unexpected_error(_index, _query):
        raise ValueError("controlled internal failure")

    monkeypatch.setattr(documents, "rank_documents", unexpected_error)
    response = client.get("/documents/search?q=database", headers={"Origin": FRONTEND_ORIGIN})
    assert response.status_code == 500
    assert response.json() == {"detail": "Unexpected server error."}
    assert response.headers["Access-Control-Allow-Origin"] == FRONTEND_ORIGIN


def test_concurrent_writes_publish_complete_index(client, sample):
    with ThreadPoolExecutor(max_workers=4) as pool:
        responses = list(pool.map(
            lambda n: client.post("/documents", json={**sample, "name": f"Concurrent {n}"}),
            range(4),
        ))
    assert [response.status_code for response in responses] == [201] * 4
    assert keyword(client, "Concurrent")["total_results"] == 4
