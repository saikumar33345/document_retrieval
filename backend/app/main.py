import logging
from contextlib import asynccontextmanager
from threading import Lock

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import InterfaceError, OperationalError, SQLAlchemyError, TimeoutError
from sqlalchemy.orm import sessionmaker
from starlette.middleware.base import RequestResponseEndpoint

from .config import frontend_origins
from .database import Base, make_engine
from .routes.documents import router
from .services.document_service import list_documents
from .services.search_index import build_index

logger = logging.getLogger(__name__)


def create_app(engine: Engine | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        db_engine = engine if engine is not None else make_engine()
        app.state.sessions = sessionmaker(db_engine, expire_on_commit=False)
        app.state.index_lock = Lock()
        app.state.search_index = None
        try:
            Base.metadata.create_all(db_engine)
        except SQLAlchemyError as error:
            logger.error("Database initialization failed (%s).", type(error).__name__)
        else:
            try:
                with app.state.sessions() as session:
                    app.state.search_index = build_index(list_documents(session))
            except Exception:
                logger.exception("Could not build the search index at startup.")
        try:
            yield
        finally:
            if engine is None:
                db_engine.dispose()

    app = FastAPI(title="Document Intelligence & Search", version="1.0.0", lifespan=lifespan)
    app.include_router(router)

    @app.exception_handler(RequestValidationError)
    async def validation_error(_request: Request, error: RequestValidationError) -> JSONResponse:
        errors = [
            {"field": ".".join(map(str, item["loc"])), "message": item["msg"]}
            for item in error.errors()
        ]
        return JSONResponse(
            status_code=422,
            content={"detail": {"message": "Check the request fields.", "errors": errors}},
        )

    @app.exception_handler(SQLAlchemyError)
    async def database_error(_request: Request, error: SQLAlchemyError) -> JSONResponse:
        unavailable = isinstance(error, (OperationalError, InterfaceError, TimeoutError))
        unavailable = unavailable or getattr(error, "connection_invalidated", False)
        sqlstate = getattr(getattr(error, "orig", None), "pgcode", None)
        logger.error("Database request failed (%s, SQLSTATE %s).", type(error).__name__, sqlstate)
        code = 503 if unavailable else 500
        message = "Database temporarily unavailable." if unavailable else "Database operation failed."
        return JSONResponse(status_code=code, content={"detail": message})

    @app.middleware("http")
    async def unexpected_error(request: Request, call_next: RequestResponseEndpoint) -> Response:
        try:
            return await call_next(request)
        except Exception:
            logger.exception("Unexpected request error.")
            return JSONResponse(status_code=500, content={"detail": "Unexpected server error."})

    # CORS wraps the error middleware so the frontend can read 500 responses.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=frontend_origins(),
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["Content-Type"],
    )

    @app.get("/health", tags=["Health"])
    def health(request: Request) -> dict[str, str]:
        with request.app.state.sessions() as session:
            session.execute(text("SELECT 1"))
        with request.app.state.index_lock:
            if request.app.state.search_index is None:
                raise HTTPException(503, "Database is reachable. Search index is unavailable.")
        return {"status": "ok"}

    return app


app = create_app()
