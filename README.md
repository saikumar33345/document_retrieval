# Document Intelligence & Search System

## Overview

A web application for storing, searching, and retrieving text documents. Users create documents manually and search using keywords or natural-language questions. A custom field-weighted BM25 engine ranks matching documents and explains their relevance.

## Features

- Create, list, view, edit, and delete documents.
- Run keyword or natural-language queries through the same ranked search engine.
- Inspect match explanations and open the full document from a result.
- Seed 15 fictional documents across five categories. Re-running the seed skips existing names.

## Technology Stack

| Technology | Role |
| --- | --- |
| React and Vite | Interactive search and document forms, with a local dev server and build tool |
| FastAPI, Pydantic, and Uvicorn | HTTP routing, validation, interactive API docs, and an ASGI server |
| PostgreSQL, SQLAlchemy, and psycopg2 | Persistent storage, transactions, constraints, and parameterized database access |
| Python regex and NLTK Snowball | Tokenization and English stemming without downloading language data |
| Python dictionaries, `Counter`, and math functions | Field-specific inverted index and custom BM25 scoring |

FastAPI was chosen for its request validation and built-in API documentation, PostgreSQL for persistent storage and relational constraints, and React for a simple interactive interface. Implementing BM25 directly provides control over ranking, field weights, and match explanations without requiring an external search service or embedding model.

## Project Architecture

```mermaid
flowchart LR
    UI[React browser app] -->|HTTP| API[FastAPI]
    API -->|CRUD via SQLAlchemy| DB[(PostgreSQL)]
    API -->|Rank queries| Index[In-memory search index]
    DB -->|Committed documents| Index
```

The backend lives in `backend/app`. The document service owns database operations, the routes coordinate writes with the search index, and the preprocessing and ranking modules handle search. The UI lives in `frontend/src` and uses a shared API client.

## Database Schema

| Field | PostgreSQL type | Rules |
| --- | --- | --- |
| `id` | Integer | Generated primary key |
| `name` | VARCHAR(160) | Required, trimmed, unique on `lower(name)` |
| `category` | VARCHAR(80) | Required and trimmed |
| `description` | VARCHAR(500) | Required and trimmed |
| `content` | Text | Required, limited to 50,000 characters by the API, with whitespace preserved |
| `created_at` | TIMESTAMP WITH TIME ZONE | Database default on insert |
| `updated_at` | TIMESTAMP WITH TIME ZONE | Database default on insert, set by the ORM when content or metadata changes |

The API rejects blank fields and returns timestamps in UTC. PostgreSQL enforces non-null columns and case-insensitive name uniqueness using its database collation.

## Search and Ranking Approach

1. Tokenize and casefold the query, discard English stop words and question filler, then stem the remaining terms with Snowball. Technical tokens such as AI, DB, OS, C++, and C# remain searchable.
2. Keep one copy of each query stem and its first spelling. Document indexing counts every occurrence for term frequency.
3. Look up each stem in a field-specific inverted index organized as `field → term → document ID → frequency`. Only documents with a matching posting are candidates.
4. Score the matches using each field's own document frequencies and average length across the full collection. Add the weighted field scores.
5. Sort by descending full-precision score and then by ascending document ID. Explain matches using the original query words. The UI displays scores to three decimal places.

```text
IDF(t) = ln(1 + (N - df(t) + 0.5) / (df(t) + 0.5))

term_score(t) =
  IDF(t) × tf × (k1 + 1)
  / (tf + k1 × (1 - b + b × field_length / avg_field_length))

k1 = 1.5, b = 0.75
score = 4 × BM25(name) + 2 × BM25(category) + 2 × BM25(description) + BM25(content)
```

`N` is the collection size, `df` counts the documents containing a term in a given field, and `tf` counts its occurrences in that field of one document. Rare terms carry more weight, repetitions have diminishing returns, and field length affects the score. The name gets the most weight because it usually identifies the topic. Category and description contribute context, and content provides supporting matches.

FastAPI builds a snapshot at startup. One lock covers each write, its PostgreSQL commit, and publication of the replacement index. Search captures a snapshot under the lock and ranks outside it. If a commit fails, the previous index stays available. If a commit succeeds but rebuilding fails, search returns 503 and the write response reports that the document change was saved. Restarting the API or completing a successful write rebuilds the index.

After text scanning, building the index takes `O(T + NF)` time and space, where `T` is indexed token occurrences, `N` is document count, and `F` is field count. Lookup and accumulation take `O(FQ + P)` for `Q` unique query terms and `P` visited postings. Ranking and explanations take `O(M log M + FM + P)` for `M` matches. Query working space is `O(Q + P + M)`, excluding returned display text.

## API Endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/health` | Check database and search index readiness |
| GET | `/documents` | List document summaries |
| POST | `/documents` | Create a document and return 201 |
| GET | `/documents/{document_id}` | Read a document and its full content |
| PUT | `/documents/{document_id}` | Update a document |
| DELETE | `/documents/{document_id}` | Delete a document and return 204 |
| GET | `/documents/search?q=JWT` | Rank documents for a keyword query |
| POST | `/documents/query` | Rank documents for a natural-language query |

A search with no matches returns 200 with an empty `results` array. Invalid requests return 422, missing documents return 404, and duplicate names return 409. Database or index outages return 503. Errors use a `detail` field.

| Scenario | HTTP status |
| --- | --- |
| Empty, invalid, or too-short query | 422 |
| Valid query with no matches | 200 |
| Nonexistent document ID | 404 |
| Missing or invalid required fields | 422 |
| Duplicate document name | 409 |
| Database or search index unavailable | 503 |

### Example queries

- `JWT` — a focused query that returns one document on the fresh seed.
- `database` — a broader query for exploring ranked matches.
- `quantum astronomy` — an unrelated query for checking the empty-result behavior.

### Example natural-language request body

```json
{"query": "Where can I find information about database design?"}
```

Response recorded from `GET /documents/search?q=JWT` on a fresh seed

```json
{
  "query": "JWT",
  "processed_terms": ["jwt"],
  "total_results": 1,
  "results": [
    {
      "id": 10,
      "name": "JWT Authentication",
      "category": "Security",
      "description": "Explain how signed JWTs establish identity in an HTTP service.",
      "relevance_score": 13.510359842992655,
      "matched_terms": ["JWT"],
      "matched_fields": {"name": ["JWT"], "content": ["JWT"]},
      "reason": "“JWT” matches the name. “JWT” matches the content."
    }
  ]
}
```

## Getting Started

The project was tested with Python 3.11, Node.js 22.14, and PostgreSQL 18. Start PostgreSQL, then clone the repository.

```powershell
git clone https://github.com/saikumar33345/document_retrieval.git
cd document_retrieval
```

Create the project database once using `psql` or pgAdmin. Use the PostgreSQL role configured for your local server.

```powershell
psql -h localhost -p 5432 -U postgres -d postgres -c "CREATE DATABASE docintel"
```

On Windows, run `psql.exe` by its full path if it is absent from PATH. For PostgreSQL 18 the default location is `C:\Program Files\PostgreSQL\18\bin\psql.exe`.

### Backend

Run these from the repository root in PowerShell.

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt
if (-not (Test-Path .\backend\.env)) { Copy-Item .\backend\.env.example .\backend\.env }
```

On macOS or Linux, use `python3 -m venv venv`, `source venv/bin/activate`, and `cp -n backend/.env.example backend/.env`.

Edit `backend/.env` and replace `YOUR_PASSWORD` with the URL-encoded password for your PostgreSQL role. Adjust the host, port, or role if needed.

| Variable | Purpose |
| --- | --- |
| `DATABASE_URL` | PostgreSQL connection string, for example `postgresql+psycopg2://postgres:YOUR_PASSWORD@localhost:5432/docintel` |
| `FRONTEND_ORIGINS` | Allowed browser origins. Defaults to `http://localhost:5173,http://127.0.0.1:5173`. |
| `VITE_API_URL` | Optional setting in `frontend/.env`. Defaults to `http://127.0.0.1:8000`. |

Seed the database before starting the API. If you seed while the API is running, restart it to index the new rows.

```powershell
cd backend
python seed.py
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Swagger UI is available at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

### Frontend

Open a second terminal at the repository root.

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

Use `npm` on macOS or Linux. Open [http://127.0.0.1:5173](http://127.0.0.1:5173). Press Ctrl+C in each server's terminal when you are done. If a startup command reports that its port is occupied, check for an already-running instance before starting another.

## Testing

With the virtual environment active, run the following from the repository root.

```powershell
cd backend
python -m pytest -q
```

The suite covers preprocessing, BM25 calculations, ranking ties, API validation, CRUD, failed writes, index rebuild failures, and concurrent writes. API tests use isolated temporary SQLite databases and a simulated PostgreSQL connection failure. To verify frontend compilation, run `npm.cmd run build` from `frontend`.

## Key Assumptions

- Users manually enter text records into a small collection.
- Search primarily handles English text.
- One backend process serves the application.
- PostgreSQL is the persistent source of truth. The in-memory index is derived from committed rows.

## Known Limitations

- Retrieval is lexical: BM25 depends on overlapping terms after preprocessing. A relevant document may be missed when a query uses synonyms or paraphrases with no shared terms. For example, a query about speeding up database reads may not retrieve an article about SQL query optimization if their processed terms do not overlap.
- Natural-language queries are reduced to searchable terms rather than interpreted semantically. The system does not reliably understand context, intent, or negation.
- Field weights are manually selected. BM25 scores express relative relevance within a query, not probabilities.
- Full index rebuilds and unpaginated results become more expensive as the collection grows. Multiple backend processes or direct database writes would require additional index synchronization.

## Future Improvements

### Semantic search

Add an embedding-based retrieval path using a sentence-transformer model. Generate embeddings for document names, descriptions, and content, and compare them with query embeddings using cosine similarity. PostgreSQL with the pgvector extension could store and search these embeddings without introducing a separate database. Embeddings would need to be refreshed when documents are created or updated and removed when documents are deleted.

This would help retrieve documents with similar meanings even when the query and document use different vocabulary. Longer documents could be split into passages to improve retrieval of specific information.

### Hybrid retrieval

Combine the existing BM25 engine with semantic search. BM25 would preserve exact keyword and technical identifier matching, while semantic retrieval would help with synonyms, paraphrases, and natural-language questions. The two ranked result lists could be combined using Reciprocal Rank Fusion (RRF), avoiding the need to directly compare raw BM25 and cosine similarity scores.

A labeled set of representative queries and relevant documents could be used to compare lexical, semantic, and hybrid retrieval using metrics such as Recall@K, MRR, and nDCG@K. This would help determine whether hybrid retrieval improves ranking quality rather than assuming it does.

Other improvements include incremental index updates, persistent indexes, pagination, and performance benchmarking on larger document collections.
