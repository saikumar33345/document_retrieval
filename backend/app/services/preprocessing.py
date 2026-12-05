import re

from nltk.stem import SnowballStemmer

TOKEN_PATTERN = re.compile(r"\b(?:c\+\+|c#)(?!\w)|\b[^\W_][\w]*", re.IGNORECASE)
STOP_WORDS = frozenset(
    """
    a an the is are was were be been being i me my you your he she it its we us our
    they them their this that these those can could would should may might will do
    does did have has had where what which who when why how about and or of to in
    for on at by from with as into if but then than so some any all such also there
    here find information please tell show give learn explain documents document
    """.split()
)
STEMMER = SnowballStemmer("english")


def normalized_tokens(text: str):
    """Yield each searchable token and its spelling in the original text."""
    for match in TOKEN_PATTERN.finditer(text):
        original = match.group()
        token = original.casefold()
        if len(token) >= 2 and token not in STOP_WORDS:
            yield STEMMER.stem(token), original


def document_terms(text: str) -> list[str]:
    """Preserve every occurrence for field lengths and term frequencies."""
    return [term for term, _ in normalized_tokens(text)]


def query_terms(text: str) -> dict[str, str]:
    """Map unique stems to their first spelling in the query."""
    terms: dict[str, str] = {}
    for term, original in normalized_tokens(text):
        terms.setdefault(term, original)
    return terms
