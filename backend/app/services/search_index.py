from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from math import log1p

from ..models import Document
from .preprocessing import document_terms

FIELD_WEIGHTS = {"name": 4.0, "category": 2.0, "description": 2.0, "content": 1.0}


@dataclass(frozen=True)
class DocumentMetadata:
    id: int
    name: str
    category: str
    description: str


@dataclass(frozen=True)
class FieldIndex:
    postings: dict[str, dict[int, int]]
    lengths: dict[int, int]
    average_length: float
    idf: dict[str, float]


@dataclass(frozen=True)
class SearchIndex:
    documents: dict[int, DocumentMetadata]
    fields: dict[str, FieldIndex]


def build_index(documents: Iterable[Document]) -> SearchIndex:
    """Build a complete snapshot whose dictionaries are read-only after publication."""
    metadata: dict[int, DocumentMetadata] = {}
    postings: dict[str, defaultdict[str, dict[int, int]]] = {
        field: defaultdict(dict) for field in FIELD_WEIGHTS
    }
    lengths: dict[str, dict[int, int]] = {field: {} for field in FIELD_WEIGHTS}

    for document in documents:
        metadata[document.id] = DocumentMetadata(
            document.id, document.name, document.category, document.description
        )
        for field in FIELD_WEIGHTS:
            counts = Counter(document_terms(getattr(document, field)))
            lengths[field][document.id] = sum(counts.values())
            for term, count in counts.items():
                postings[field][term][document.id] = count

    total = len(metadata)
    fields: dict[str, FieldIndex] = {}
    for field in FIELD_WEIGHTS:
        average = sum(lengths[field].values()) / total if total else 0.0
        idf = {}
        for term, matches in postings[field].items():
            frequency = len(matches)
            idf[term] = log1p((total - frequency + 0.5) / (frequency + 0.5))
        fields[field] = FieldIndex(dict(postings[field]), lengths[field], average, idf)
    return SearchIndex(metadata, fields)
