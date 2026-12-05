from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..models import NAME_INDEX, Document
from ..schemas import DocumentInput


def list_documents(session: Session) -> list[Document]:
    return list(session.scalars(select(Document).order_by(Document.id)))


def get_document(session: Session, document_id: int) -> Document:
    document = session.get(Document, document_id)
    if document is None:
        raise HTTPException(404, "Document not found.")
    return document


def create_document(session: Session, data: DocumentInput) -> Document:
    document = Document(**data.model_dump())
    session.add(document)
    commit_document(session)
    return document


def update_document(session: Session, document_id: int, data: DocumentInput) -> Document:
    document = get_document(session, document_id)
    for field, value in data.model_dump().items():
        setattr(document, field, value)
    commit_document(session)
    return document


def delete_document(session: Session, document_id: int) -> None:
    session.delete(get_document(session, document_id))
    commit_document(session)


def commit_document(session: Session) -> None:
    try:
        # Populate generated IDs and timestamps before the transaction is committed.
        session.flush()
        session.commit()
    except IntegrityError as error:
        session.rollback()
        constraint = getattr(getattr(error.orig, "diag", None), "constraint_name", None)
        if constraint == NAME_INDEX or f"index '{NAME_INDEX}'" in str(error.orig):
            raise HTTPException(409, "A document with that name already exists.") from error
        raise
    except Exception:
        session.rollback()
        raise
