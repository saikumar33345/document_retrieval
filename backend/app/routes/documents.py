import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request, Response
from sqlalchemy.orm import Session

from ..database import get_session
from ..models import Document
from ..schemas import (
    QUERY_LENGTH,
    DocumentDetail,
    DocumentInput,
    DocumentSummary,
    SearchInput,
    SearchResponse,
)
from ..services import document_service
from ..services.search_index import build_index
from ..services.search_service import EmptyQueryError, rank_documents

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/documents", tags=["Documents"])
DatabaseSession = Annotated[Session, Depends(get_session)]
DocumentId = Annotated[int, Path(ge=1, le=2_147_483_647)]


@router.post("", response_model=DocumentDetail, status_code=201)
def create_document(body: DocumentInput, session: DatabaseSession, request: Request) -> Document:
    with request.app.state.index_lock:
        document = document_service.create_document(session, body)
        rebuild_after_write(request, document.id)
    return document


@router.get("", response_model=list[DocumentSummary])
def list_documents(session: DatabaseSession) -> list[Document]:
    return document_service.list_documents(session)


@router.get("/search", response_model=SearchResponse)
def keyword_search(request: Request, q: Annotated[str, Query(max_length=QUERY_LENGTH)]) -> SearchResponse:
    return search(request, q)


@router.post("/query", response_model=SearchResponse)
def natural_language_search(body: SearchInput, request: Request) -> SearchResponse:
    return search(request, body.query)


@router.get("/{document_id}", response_model=DocumentDetail)
def get_document(document_id: DocumentId, session: DatabaseSession) -> Document:
    return document_service.get_document(session, document_id)


@router.put("/{document_id}", response_model=DocumentDetail)
def update_document(
    document_id: DocumentId, body: DocumentInput, session: DatabaseSession, request: Request
) -> Document:
    with request.app.state.index_lock:
        document = document_service.update_document(session, document_id, body)
        rebuild_after_write(request, document_id)
    return document


@router.delete("/{document_id}", status_code=204)
def delete_document(document_id: DocumentId, session: DatabaseSession, request: Request) -> Response:
    with request.app.state.index_lock:
        document_service.delete_document(session, document_id)
        rebuild_after_write(request, document_id)
    return Response(status_code=204)


def search(request: Request, query: str) -> SearchResponse:
    # A search holds one complete snapshot while writes may publish a new one.
    with request.app.state.index_lock:
        snapshot = request.app.state.search_index
    if snapshot is None:
        raise HTTPException(503, "Search temporarily unavailable. Restart the backend to rebuild the index.")
    try:
        return rank_documents(snapshot, query)
    except EmptyQueryError as error:
        raise HTTPException(422, str(error)) from error


def rebuild_after_write(request: Request, document_id: int) -> None:
    # The caller holds the write lock across commit, rebuild, and publication.
    try:
        with request.app.state.sessions() as session:
            new_index = build_index(document_service.list_documents(session))
    except Exception:
        request.app.state.search_index = None
        logger.exception("Search rebuild failed after committing document %s.", document_id)
        raise HTTPException(
            503,
            {
                "code": "mutation_committed_index_unavailable",
                "message": "The document change was saved, but search is temporarily unavailable.",
                "document_id": document_id,
            },
        ) from None
    request.app.state.search_index = new_index
