from datetime import UTC, datetime

from sqlalchemy import CheckConstraint, DateTime, Index, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base

NAME_LENGTH = 160
CATEGORY_LENGTH = 80
DESCRIPTION_LENGTH = 500
CONTENT_LENGTH = 50_000
NAME_INDEX = "uq_documents_name_lower"


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(NAME_LENGTH), nullable=False)
    category: Mapped[str] = mapped_column(String(CATEGORY_LENGTH), nullable=False)
    description: Mapped[str] = mapped_column(String(DESCRIPTION_LENGTH), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=lambda: datetime.now(UTC),
        nullable=False,
    )

    __table_args__ = (
        Index(NAME_INDEX, func.lower(name), unique=True),
        CheckConstraint("length(trim(name)) > 0", name="ck_documents_name"),
        CheckConstraint("length(trim(category)) > 0", name="ck_documents_category"),
        CheckConstraint("length(trim(description)) > 0", name="ck_documents_description"),
        CheckConstraint(
            f"length(trim(content)) BETWEEN 1 AND {CONTENT_LENGTH}", name="ck_documents_content"
        ),
    )
