from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.engine import URL
from sqlalchemy.exc import OperationalError

from app.main import create_app
from app.routes import documents


@pytest.fixture
def client(tmp_path):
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
    assert client.post("/documents", json={**sample, "name": "  DATABASE DESIGN  "}).status_code == 409
    second = client.post("/documents", json={**sample, "name": "Other"}).json()
    assert client.put(f"/documents/{second['id']}", json=sample).status_code == 409
    assert client.get(f"/documents/{second['id']}").json()["name"] == "Other"
    assert keyword(client, "Other")["results"][0]["id"] == second["id"]
    assert client.get(f"/documents/{first['id']}").json()["name"] == sample["name"]


@pytest.mark.parametrize("invalid", [
    {"content": ""}, {"content": "  \n\t "}, {"name": " \t "},
    {"description": "a" * 501}, {"category": "a\x00b"},
])
def test_invalid_document_fields(client, sample, invalid):
    response = client.post("/documents", json={**sample, **invalid})
    assert response.status_code == 422
    errors = response.json()["detail"]["errors"]
    assert errors[0]["field"] == f"body.{next(iter(invalid))}"
    assert "input" not in errors[0]


def test_missing_fields_and_malformed_json(client):
    assert client.post("/documents", json={"name": "Only a name"}).status_code == 422
    assert client.post("/documents", content="{", headers={"Content-Type": "application/json"}).status_code == 422
    assert client.post("/documents/query", json={"q": "database"}).status_code == 422


@pytest.mark.parametrize("document_id", ["not-an-int", "0", "-1", "2147483648"])
def test_invalid_id(client, document_id):
    assert client.get(f"/documents/{document_id}").status_code == 422


@pytest.mark.parametrize("query", ["", "  ", "where can I", "?!?!", "x", "a" * 501])
def test_invalid_queries_in_both_modes(client, query):
    keyword(client, query, 422)
    assert client.post("/documents/query", json={"query": query}).status_code == 422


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

    def fail_commit(_):
        raise OperationalError("COMMIT", None, OSError("simulated database failure"))

    event.listen(session_factory, "before_commit", fail_commit)
    try:
        response = client.put(f"/documents/{original['id']}", json={**sample, "name": "Did not commit"})
        assert response.status_code == 503
        assert response.json()["detail"] == "Database temporarily unavailable."
    finally:
        event.remove(session_factory, "before_commit", fail_commit)

    assert client.get(f"/documents/{original['id']}").json()["name"] == sample["name"]
    assert keyword(client, "commit")["total_results"] == 0
    assert keyword(client, "database")["total_results"] == 1


def test_concurrent_writes_publish_complete_index(client, sample):
    with ThreadPoolExecutor(max_workers=4) as pool:
        responses = list(pool.map(
            lambda n: client.post("/documents", json={**sample, "name": f"Concurrent {n}"}),
            range(4),
        ))
    assert [response.status_code for response in responses] == [201] * 4
    assert keyword(client, "Concurrent")["total_results"] == 4
