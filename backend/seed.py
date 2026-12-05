from sqlalchemy import func
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import SQLAlchemyError

from app.database import Base, make_engine
from app.models import Document

# Each tuple contains a name, category, short description, and full document text.
SAMPLES = [
    (
        "Database Design Fundamentals",
        "Database",
        "Model entities and relationships for a small lending library.",
        "Start a relational database design by listing the questions that the library staff "
        "needs to answer. Store books and borrowers separately, and connect them through a "
        "loans table. Use primary keys to identify rows and foreign keys to enforce valid "
        "relationships. Normalization keeps a change to a borrower address in one place. "
        "Review the DB schema with sample checkout and return records before migration.",
    ),
    (
        "SQL Query Optimization",
        "Database",
        "Use query plans to improve a slow reporting query.",
        "A monthly sales report initially reads the entire orders table. Use EXPLAIN to "
        "inspect the SQL query plan and compare estimated row counts with observed counts. "
        "Filter by the date range early and return only the columns the report needs. "
        "Test an index on the order date when the filter is selective, and measure the "
        "latency before and after to validate the optimization.",
    ),
    (
        "Database Indexing Strategies",
        "Database",
        "Choose indexes for common lookups and measure their trade-offs.",
        "A B-tree index helps with exact and range lookups on a catalog of equipment. "
        "For a SQL query that filters on location and sorts by last inspection date, "
        "evaluate a composite index ordered by those columns. Each additional index "
        "takes storage and adds work to inserts and updates. Check query plans and "
        "production-like workloads before adding overlapping indexes.",
    ),
    (
        "REST API Development",
        "Backend",
        "Design a small HTTP API for reserving study rooms.",
        "Model reservations as resources with stable identifiers and use HTTP methods "
        "for standard operations. Return a 201 response when a reservation is created "
        "and a 404 response when a requested reservation does not exist. Apply input "
        "validation at the API boundary and distinguish client errors from server "
        "failures. Publish an OpenAPI description for the browser client.",
    ),
    (
        "FastAPI Request Validation",
        "Backend",
        "Validate incoming JSON for a community workshop booking API.",
        "A Pydantic model describes the workshop title, start time, and available seats. "
        "Set bounds on the seat count and strip surrounding whitespace from the title. "
        "FastAPI returns structured validation errors before the handler writes to "
        "the database. Keep request and response schemas separate when the API adds "
        "server-generated fields such as IDs and timestamps.",
    ),
    (
        "Database Connection Pooling",
        "Backend",
        "Reuse database connections across requests in a small catalog service.",
        "Opening a PostgreSQL connection for every HTTP request adds setup latency. "
        "A SQLAlchemy engine maintains a pool, and a session borrows a connection when "
        "it needs to execute a statement. Commit short transactions promptly and close "
        "the session after each request. Set a pool limit that leaves capacity for "
        "administrative connections and other applications.",
    ),
    (
        "React Component Architecture",
        "Frontend",
        "Break a library catalog interface into reusable components.",
        "A catalog page can compose a search form, a list, and a document card. Pass "
        "the displayed values to the card as props and use a callback for selection. "
        "Keep fetched results in the page when several React components need the same "
        "data. Give list items stable keys based on document IDs so edits preserve "
        "component identity.",
    ),
    (
        "React State Management",
        "Frontend",
        "Choose where to keep state in an interactive reading list.",
        "Keep a form draft in local React state while lifting shared filter state "
        "to the nearest common parent. Derive the visible reading list from the "
        "selected filter rather than storing a second copy. Model loading, success, "
        "and failure explicitly for API requests. Use a reducer when related "
        "updates make the state transitions difficult to follow.",
    ),
    (
        "Responsive Web Design",
        "Frontend",
        "Adapt a course directory to narrow and wide screens.",
        "Begin with a single-column layout that fits a phone. Use CSS grid to add "
        "columns when the viewport has room, and let long labels wrap. Keep form "
        "controls readable and give links and buttons visible keyboard focus. "
        "Check the page at several widths and with enlarged text.",
    ),
    (
        "JWT Authentication",
        "Security",
        "Explain how signed JWTs establish identity in an HTTP service.",
        "A service can issue a short-lived JWT after validating a user session. "
        "A receiving API verifies the signature and checks expiration, issuer, "
        "and audience before using claims. Signing establishes integrity and "
        "authenticity, while transport encryption protects the token in transit. "
        "Avoid placing private profile details in its readable payload.",
    ),
    (
        "Password Hashing Techniques",
        "Security",
        "Store password verifiers for a fictional membership directory.",
        "Use a dedicated password hashing function such as Argon2id and generate "
        "a unique salt for each password. Tune the work factors to fit the "
        "service's resource budget while maintaining reasonable login latency. "
        "Compare a submitted password using the library's verification routine. "
        "Keep plaintext passwords out of database records and application logs.",
    ),
    (
        "Web Application Security",
        "Security",
        "Review defensive defaults for a small document portal.",
        "Validate request data on the server and bind parameters in every SQL "
        "statement. Render user-provided document text as text in the browser. "
        "Use explicit trusted origins for cross-origin API calls and avoid sending "
        "configuration details in error responses. Review package updates and "
        "exercise error paths alongside normal user flows.",
    ),
    (
        "Docker Container Fundamentals",
        "DevOps",
        "Describe how an image packages a fictional command-line tool.",
        "An image packages a tool and its runtime dependencies in layers. A "
        "container starts a process from the image with an isolated filesystem "
        "view. Volumes can hold output that should survive container removal. "
        "A small base image and a clear build recipe make it easier to reproduce "
        "a release and investigate dependency changes.",
    ),
    (
        "CI/CD Pipeline Overview",
        "DevOps",
        "Automate checks for an open-source event calendar.",
        "Start the pipeline by installing dependencies from the repository's "
        "lock files. Run unit tests and a frontend build on each proposed change "
        "so reviewers can see failures before merging. Store build outputs with "
        "the commit identifier for traceability. Publish a versioned release "
        "after the required checks pass.",
    ),
    (
        "Application Logging and Monitoring",
        "DevOps",
        "Track reliability signals for a neighborhood catalog.",
        "Record errors with a request identifier, operation name, and elapsed "
        "time, while omitting credentials and personal data. Measure request "
        "latency and error rates, and use a health endpoint to check service "
        "readiness. Investigate a spike by comparing the timing with database "
        "availability and recent changes.",
    ),
]


def seed() -> int:
    engine = make_engine()
    try:
        Base.metadata.create_all(engine)
        fields = ("name", "category", "description", "content")
        statement = insert(Document).values([dict(zip(fields, sample)) for sample in SAMPLES])
        statement = statement.on_conflict_do_nothing(index_elements=[func.lower(Document.name)])
        with engine.begin() as connection:
            return connection.execute(statement).rowcount
    finally:
        engine.dispose()


if __name__ == "__main__":
    try:
        print(f"Seed complete. Inserted {seed()} documents.")
    except SQLAlchemyError as error:
        raise SystemExit(f"Could not seed the database ({type(error).__name__}).") from None
