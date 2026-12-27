from __future__ import annotations

import re

WORD_RE = re.compile(r"[a-z0-9]+", re.IGNORECASE)
COURSE_CODE_RE = re.compile(r"\b\d{2}[A-Z]{2,3}\d{2,3}[A-Z]?\b", re.IGNORECASE)
SEMESTER_QUERY_RE = re.compile(
    r"\b(?:semester\s+(?P<after>first|second|third|fourth|fifth|sixth|seventh|eighth|"
    r"one|two|three|four|five|six|seven|eight|1st|2nd|3rd|4th|5th|6th|7th|8th|"
    r"[1-8]|VIII|VII|VI|IV|V|III|II|I)|"
    r"(?P<before>first|second|third|fourth|fifth|sixth|seventh|eighth|"
    r"one|two|three|four|five|six|seven|eight|1st|2nd|3rd|4th|5th|6th|7th|8th|"
    r"[1-8]|VIII|VII|VI|IV|V|III|II|I)\s+semester)\b",
    re.IGNORECASE,
)
SEMESTER_HEADING_RE = re.compile(
    r"\bSEMESTER\s*:\s*(VIII|VII|VI|IV|V|III|II|I|[1-8])\b",
    re.IGNORECASE,
)
SEMESTER_VALUES = {
    "first": 1, "one": 1, "1st": 1, "i": 1, "1": 1,
    "second": 2, "two": 2, "2nd": 2, "ii": 2, "2": 2,
    "third": 3, "three": 3, "3rd": 3, "iii": 3, "3": 3,
    "fourth": 4, "four": 4, "4th": 4, "iv": 4, "4": 4,
    "fifth": 5, "five": 5, "5th": 5, "v": 5, "5": 5,
    "sixth": 6, "six": 6, "6th": 6, "vi": 6, "6": 6,
    "seventh": 7, "seven": 7, "7th": 7, "vii": 7, "7": 7,
    "eighth": 8, "eight": 8, "8th": 8, "viii": 8, "8": 8,
}

QUERY_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "been", "being", "but", "by",
    "can", "could", "did", "do", "does", "for", "from", "had", "has", "have",
    "how", "if", "in", "into", "is", "it", "its", "may", "might", "of", "on",
    "or", "should", "that", "the", "their", "them", "there", "these", "this",
    "those", "through", "to", "under", "was", "were", "what", "when", "where",
    "which", "who", "why", "will", "with", "would", "current", "student",
    "students", "entire", "number", "tech",
}

DOCUMENT_CONTEXT_TERMS = {
    "ai", "artificial", "btech", "chennai", "college", "course", "courses",
    "curriculum", "data", "engineering", "intelligence", "nandha", "anna",
    "chennai", "program", "programme", "r22", "science", "university",
}


def query_terms(text: str, include_document_terms: bool = False) -> set[str]:
    terms = {token.lower() for token in WORD_RE.findall(text) if len(token) > 1}
    terms -= QUERY_STOPWORDS
    if not include_document_terms:
        terms -= DOCUMENT_CONTEXT_TERMS
    return terms


def course_codes(text: str) -> list[str]:
    return list(dict.fromkeys(match.upper() for match in COURSE_CODE_RE.findall(text)))


def semester_number(text: str) -> int | None:
    match = SEMESTER_QUERY_RE.search(text)
    if not match:
        return None
    value = (match.group("after") or match.group("before") or "").lower()
    return SEMESTER_VALUES.get(value)


def semester_heading_number(text: str) -> int | None:
    match = SEMESTER_HEADING_RE.search(text)
    if not match:
        return None
    return SEMESTER_VALUES.get(match.group(1).lower())


def is_semester_syllabus_query(text: str) -> bool:
    if semester_number(text) is None:
        return False
    terms = query_terms(text)
    return bool(terms & {"syllabus", "subjects", "courses", "curriculum"})


def phrase_match_score(question: str, passage: str) -> float:
    tokens = [token.lower() for token in WORD_RE.findall(question)]
    tokens = [token for token in tokens if token not in QUERY_STOPWORDS]
    if len(tokens) < 2:
        return 0.0
    passage_tokens = [
        token.lower() for token in WORD_RE.findall(passage)
        if token.lower() not in QUERY_STOPWORDS
    ]
    best = 0
    for size in range(2, min(5, len(tokens)) + 1):
        query_phrases = {
            tuple(tokens[start:start + size])
            for start in range(len(tokens) - size + 1)
        }
        passage_phrases = {
            tuple(passage_tokens[start:start + size])
            for start in range(max(0, len(passage_tokens) - size + 1))
        }
        if query_phrases & passage_phrases:
            best = size
    return best / min(5, len(tokens))


def evidence_coverage(question: str, passages: list[str]) -> tuple[float, set[str]]:
    terms = query_terms(question)
    if not terms:
        return 0.0, set()
    passage_terms = {
        token.lower()
        for passage in passages
        for token in WORD_RE.findall(passage)
    }
    matched = terms & passage_terms
    return len(matched) / len(terms), matched


def has_sufficient_evidence(question: str, passages: list[str]) -> bool:
    if not passages:
        return False

    semester = semester_number(question)
    if semester is not None and is_semester_syllabus_query(question):
        return any(semester_heading_number(passage) == semester for passage in passages)

    coverage, matched = evidence_coverage(question, passages)
    codes = course_codes(question)
    passage_text = "\n".join(passages).upper()
    matching_codes = sum(1 for code in codes if code in passage_text)

    if codes:
        return matching_codes > 0 and coverage >= 0.3
    if len(query_terms(question)) == 1:
        return coverage == 1.0
    has_specific_anchor = any(
        re.fullmatch(r"\d{1,4}|i{1,3}|iv|v|vi{0,3}|ix|x", term, re.IGNORECASE)
        for term in matched
    )
    if " and " in question.lower():
        return len(matched) >= 2 and (
            coverage > 0.5 or (coverage >= 0.5 and len(matched) >= 3)
        )
    return len(matched) >= 2 and (
        coverage >= 0.5 or (coverage >= 0.4 and has_specific_anchor)
    )
