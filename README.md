# Document Intelligence & Search

A local web application for storing manually entered text documents and finding them with keywords or natural-language questions. Each result shows its relevance score and the original query words that matched each field.

## Assignment requirements

- [x] Create, list, view, edit, and delete text documents.
- [x] Run ranked keyword searches and natural-language queries through one retrieval engine.
- [x] Calculate field-weighted BM25 from scratch using a field-specific inverted index.
- [x] Explain each result using actual term and field matches.
- [x] Populate the database with 15 fictional technical documents across five categories.
- [x] Handle invalid input, duplicate names, missing documents, and service failures.
- [x] Provide a responsive interface and automated tests.

## Stack

| Technology | Role |
| --- | --- |
| React with JavaScript and Vite | Interactive forms, document management, and a fast local dev server |
| Python, FastAPI, and Uvicorn | Typed REST endpoints, OpenAPI docs, and a lifespan hook for index startup |
| PostgreSQL, SQLAlchemy 2.x, and psycopg2-binary | Durable records, database constraints, sessions, and parameterized SQL |
| Pydantic and python-dotenv | Request and response models and local environment configuration |
| Python regex and NLTK Snowball | Tokenization and English stemming without corpus downloads |
| Python dictionaries and Counter | Inverted postings, term frequencies, and custom BM25 scoring |
| pytest and FastAPI TestClient | Isolated unit and API integration tests |
| Git and GitHub | Local version history and submission |

## Project structure

```text
document_retrieval/
├── backend/
│   ├── app/
│   │   ├── main.py                  App lifespan, CORS, and error handling
│   │   ├── config.py                Environment variables
│   │   ├── database.py              Engine and session dependency
│   │   ├── models.py                Documents table and database constraints
│   │   ├── schemas.py               Request and response models
│   │   ├── routes/documents.py       CRUD and search HTTP endpoints
│   │   └── services/
│   │       ├── document_service.py  Database reads, writes, and transaction handling
│   │       ├── preprocessing.py     Tokenization, stop words, and stemming
│   │       ├── search_index.py      Postings and collection statistics
│   │       └── search_service.py    BM25 ranking and explanations
│   ├── tests/
│   ├── seed.py
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── components/              Document detail dialog
│   │   ├── pages/                   Search, management, and document forms
│   │   ├── services/api.js          API calls and response error handling
│   │   ├── App.jsx
│   │   └── styles.css
│   ├── package.json
│   ├── package-lock.json
│   └── .env.example
├── .gitignore
└── README.md
```

The React client calls FastAPI over HTTP. CRUD routes use one SQLAlchemy session per request. PostgreSQL owns the records and the server publishes an in-memory index snapshot for search.

## Local setup

Use Python 3.11, PostgreSQL, and Node.js 22.12 or later on the 22.x line. Start PostgreSQL and create a separate database named `docintel`. Run the following once in PowerShell, adjusting the PostgreSQL installation path and role if needed. The password prompt is interactive.

```powershell
& 'C:\Program Files\PostgreSQL\18\bin\psql.exe' -h localhost -p 5432 -U postgres -d postgres -c 'CREATE DATABASE docintel'
```

On macOS or Linux, run the same command with `psql` from your PATH. If `docintel` already exists for this project, reuse it.

### Backend

Run from the repository root. On a first setup, copy the example configuration and replace `YOUR_PASSWORD` with the URL-encoded password for your local database role. Keep the real `.env` local.

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt
if (-not (Test-Path .\backend\.env)) { Copy-Item .\backend\.env.example .\backend\.env }
```

If PowerShell blocks activation, run `Set-ExecutionPolicy -Scope Process RemoteSigned` for the current terminal. On macOS or Linux, run `python3 -m venv venv` and `source venv/bin/activate`.

| Variable | Purpose |
| --- | --- |
| `DATABASE_URL` | PostgreSQL URL such as `postgresql+psycopg2://postgres:YOUR_PASSWORD@localhost:5432/docintel` |
| `FRONTEND_ORIGINS` | Comma-separated CORS origins. Defaults to `http://localhost:5173,http://127.0.0.1:5173`. |
| `VITE_API_URL` | Backend base URL in `frontend/.env`. Defaults to `http://127.0.0.1:8000`. |

Seed the sample data before the first backend start.

```powershell
cd backend
python seed.py
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

The seed uses PostgreSQL conflict handling with the case-insensitive name index. Reruns leave existing records intact. If you run the seed while the backend is live, restart it to load the new rows into memory. Swagger UI is available at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

### Frontend

Open a second terminal at the repository root. If you change the API host or port, copy `frontend/.env.example` to `frontend/.env` and set `VITE_API_URL`.

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

On macOS or Linux, use `npm` in place of `npm.cmd`. Open [http://127.0.0.1:5173](http://127.0.0.1:5173).

## Database schema

| Column | PostgreSQL type | Notes |
| --- | --- | --- |
| `id` | Integer | Generated primary key |
| `name` | VARCHAR(160) | Required, trimmed, unique on `lower(name)` |
| `category` | VARCHAR(80) | Required, trimmed |
| `description` | VARCHAR(500) | Required, trimmed |
| `content` | Text | Required, up to 50,000 characters, with line breaks and spacing preserved |
| `created_at` | Timestamp with time zone | Database default at creation, serialized as UTC |
| `updated_at` | Timestamp with time zone | Database default at creation, set by SQLAlchemy when a record changes, serialized as UTC |

The API rejects whitespace-only fields. PostgreSQL enforces required columns and a case-insensitive unique index on `lower(name)` using the database collation. Thus `Database Guide` and `database guide` conflict even if two requests arrive at the same time.

## API

| Method | Path | Successful response |
| --- | --- | --- |
| GET | `/health` | 200 with `{"status":"ok"}` when the database and index are ready |
| POST | `/documents` | 201 with the created document |
| GET | `/documents` | 200 with summaries ordered by ID |
| GET | `/documents/search?q=database` | 200 with ranked results |
| POST | `/documents/query` | 200 with ranked results |
| GET | `/documents/{document_id}` | 200 with full content and timestamps |
| PUT | `/documents/{document_id}` | 200 with the updated document |
| DELETE | `/documents/{document_id}` | 204 with no body |

Use this body for POST and PUT document requests.

```json
{
  "name": "Campus Network Guide",
  "category": "Infrastructure",
  "description": "Notes on the campus network and DNS.",
  "content": "The campus resolver caches DNS records for their configured lifetime."
}
```

Use this body for `POST /documents/query`.

```json
{"query": "Where can I find information about designing databases?"}
```

The following response was recorded from `GET /documents/search?q=JWT` on a freshly seeded database.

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
      "relevance_score": 13.50268265516727,
      "matched_terms": ["JWT"],
      "matched_fields": {"name": ["JWT"], "content": ["JWT"]},
      "reason": "“JWT” matches the name. “JWT” matches the content."
    }
  ]
}
```

An unmatched search still returns 200 with `total_results: 0` and an empty `results` array. A missing document yields 404, a duplicate name yields 409, and invalid IDs, bodies, fields or queries yield 422. Unavailable database or search services yield 503. Unexpected server failures yield 500 with a generic message. Errors use a `detail` field with a message or a structured object. The server logs failures and the UI displays readable feedback.

## How search works

1. **Preprocess.** Regex splits text into tokens and keeps common identifiers such as C++, C#, and SQL_JOIN. The backend casefolds tokens, removes common English stop words and question filler, then applies the English Snowball stemmer. Terms such as AI, DB, and OS survive the two-character minimum. The query keeps the first original spelling for each unique stem, while document indexing counts every occurrence.
2. **Find candidates.** For each query stem and searchable field, look up the posting list. Its entries identify the matching documents and their term frequencies. The union of these entries supplies the candidates.
3. **Score.** Add each posting's BM25 contribution using that field's statistics and weight. Field statistics cover the entire collection, including documents outside the candidate set.
4. **Rank and explain.** Sort positive scores by descending score and then ascending document ID. Match explanations use the original query words recorded for each field. The API returns full-precision scores and the UI rounds to three decimal places.

For example, `Where can I find information about designing and optimizing databases?` yields `design`, `optim`, and `databas` after preprocessing. Queries that produce no stems receive 422.

### BM25 calculation

```text
IDF(t) = ln(1 + (N - df(t) + 0.5) / (df(t) + 0.5))

term_score(t) =
  IDF(t) * tf * (k1 + 1)
  / (tf + k1 * (1 - b + b * field_length / average_field_length))

k1 = 1.5
b  = 0.75

score = 4 * BM25(name) + 2 * BM25(category) + 2 * BM25(description) + BM25(content)
```

Term frequency (`tf`) is the count within the current document field. Inverse document frequency (IDF) uses the count of documents containing the term in that field (`df`) and the collection size (`N`). It gives more weight to rarer terms. The denominator makes repeated occurrences less influential as their count grows and adjusts for the length of the field relative to its collection average. An absent term contributes zero.

The name receives the highest weight because it typically identifies the document's main topic. The category and description give short contextual signals. Full content contributes supporting evidence. These weights are manually chosen for the assignment. This implementation sums four independent BM25 scores, a custom field-weighted approach.

### Indexing and synchronization

```text
field → stem → document ID → term frequency
```

Each field index also stores per-document token lengths, an average length, and precomputed IDF. Document frequency is the length of a posting list. A separate metadata map holds names, categories, and descriptions for results.

FastAPI builds a snapshot during startup. A single process-local lock serializes each CRUD write, database commit, construction of a new snapshot from committed rows, and publication. Searches take the lock briefly to capture the snapshot and then release it before ranking. A search already holding an older snapshot can finish consistently while a write publishes a new one. A rolled-back transaction leaves the published snapshot intact.

If a commit succeeds and the rebuild fails, the API removes the stale snapshot and returns 503 with `detail.code` set to `mutation_committed_index_unavailable`, the document ID, and a message confirming that the change was saved. Document reads still come from PostgreSQL. Restart the backend to rebuild the index from the committed data. A subsequent successful write also rebuilds it.

### Complexity

Let `T` be the total indexed token occurrences, `N` the number of documents, `F` the number of searchable fields, `Q` the number of unique query stems, `P` the total postings visited, and `M` the number of matching documents.

| Operation | Cost |
| --- | --- |
| Build counters, postings, lengths, and IDF | `O(T + NF)` after scanning the input text |
| Stored search index | `O(T + NF)` upper bound, plus display metadata |
| Candidate lookup and score accumulation | `O(FQ + P)` after processing the query text |
| Rank and assemble explanations | `O(M log M + FM + P)`. With four fields fixed, the `FM` term is bounded by a constant times `P`. |
| Query working space | `O(Q + P + M)` for terms, scores, matches, and results |

Preprocessing also scans the original characters, including characters in discarded tokens. A full rebuild reads the corpus from PostgreSQL and briefly holds both the old and new indexes. This keeps write behavior easy to reason about for a small collection. Rebuild latency and peak memory grow with the corpus.

## Verification

Run from the repository root with the virtual environment active.

```powershell
cd backend
python -m pytest -q
```

API tests use an isolated temporary SQLite database per test. They cover CRUD, conflicts, validation, both search modes, concurrent writes, and recovery from failed commits or index builds. Search tests check a hand-calculated score, field-specific statistics, candidate selection, ties, and ranking equivalence against a straightforward scan. PostgreSQL was separately exercised with the real seed, CRUD, duplicate-name constraint, and search updates.

The verification run passed 41 pytest tests. Chrome checks covered keyboard submission, both search modes, document details, create, prefilled edit, confirmed delete, and the refreshed rankings. The search layout was also checked at a 390-pixel viewport.

To check frontend compilation, run the following from `frontend`.

```powershell
npm.cmd run build
```

| Query | First result on the seed data | Matches |
| --- | --- | ---: |
| database | Database Connection Pooling | 7 |
| database design | Database Design Fundamentals | 9 |
| JWT | JWT Authentication | 1 |
| React components | React Component Architecture | 2 |
| SQL indexing | Database Indexing Strategies | 3 |
| Where can I find information about designing databases? | Database Design Fundamentals | 9 |
| How can I optimize SQL queries? | SQL Query Optimization | 3 |
| What documents explain React state management? | React State Management | 2 |
| quantum astronomy | No matches | 0 |
| database database database | Database Connection Pooling | 7 |
| DB | Database Design Fundamentals | 1 |
| where can I find | HTTP 422 | |
| Empty query | HTTP 422 | |

## Assumptions and limitations

- Retrieval is English-focused and lexical. Synonyms require overlapping normalized terms, and question preprocessing cannot reliably interpret intent or negation.
- BM25 scores are query-specific numerical relevance measures. They do not represent probabilities.
- Field weights are manually selected. Ranking quality depends on the vocabulary and composition of the collection.
- The index is in memory and assumes one backend process. Direct PostgreSQL writes require an index rebuild, typically by restarting the backend.
- A complete rebuild after each mutation and an unpaginated result set suit the small assignment collection. Larger corpora would increase write latency, memory use, and response sizes.

Future work could add top-K retrieval and pagination, incremental or persistent indexing, synchronization across workers, phrase matching, synonym expansion, and larger-scale performance benchmarks. Sentence embeddings and hybrid retrieval could be evaluated against a labeled dataset for synonym-heavy questions.

## Interview and live demo

1. Search for `database design` and point out the score and matched fields.
2. Switch to natural-language mode and ask `How can I optimize SQL queries?`. Open the first result and show its full text and UTC timestamps.
3. Create a document with a unique term such as `ammonite`. Search for it, edit the term to `trilobite`, and search again. Delete the document and show that the latest term returns zero results.
4. Try `quantum astronomy` and a stop-word-only query to show the difference between an empty result and invalid input.

| Interview question | Answer |
| --- | --- |
| Why index each field? | It gives each field its own length and frequency statistics, so common terms in content do not dilute their rarity in titles. Field weights let the title carry more influence. |
| Why use an inverted index? | A lookup jumps directly to matching document IDs and frequencies. Query work follows the number of postings visited instead of processing the entire corpus. |
| Why deduplicate query terms? | Repeating a query word should preserve the ranking. Document repetitions still affect term frequency through BM25 saturation. |
| Why rebuild after commit? | PostgreSQL is the source of truth. Building from committed rows and swapping the snapshot under the write lock prevents a slower rebuild from publishing stale state. |
| Why use lexical retrieval for questions? | It is transparent and runs locally. Stemming and stop-word removal make many questions searchable with the same engine as keywords. Answers involving synonyms or negation can still be missed. |
