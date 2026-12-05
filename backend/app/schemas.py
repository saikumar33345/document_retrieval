from datetime import UTC, datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints, field_validator

from .models import CATEGORY_LENGTH, CONTENT_LENGTH, DESCRIPTION_LENGTH, NAME_LENGTH

QUERY_LENGTH = 500
QueryText = Annotated[str, StringConstraints(max_length=QUERY_LENGTH)]


class DocumentInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=NAME_LENGTH)]
    category: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=CATEGORY_LENGTH)]
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=DESCRIPTION_LENGTH)]
    content: Annotated[str, StringConstraints(min_length=1, max_length=CONTENT_LENGTH)]

    @field_validator("name", "category", "description", "content")
    @classmethod
    def validate_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("This field cannot be blank.")
        if "\x00" in value:
            raise ValueError("Null characters are invalid.")
        return value


class DocumentSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    category: str
    description: str
    created_at: datetime
    updated_at: datetime

    @field_validator("created_at", "updated_at")
    @classmethod
    def utc_timestamp(cls, value: datetime) -> datetime:
        return value.astimezone(UTC) if value.tzinfo else value.replace(tzinfo=UTC)


class DocumentDetail(DocumentSummary):
    content: str


class SearchInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query: QueryText


class SearchResult(BaseModel):
    id: int
    name: str
    category: str
    description: str
    relevance_score: float
    matched_terms: list[str]
    matched_fields: dict[str, list[str]]
    reason: str


class SearchResponse(BaseModel):
    query: str
    processed_terms: list[str]
    total_results: int
    results: list[SearchResult]
