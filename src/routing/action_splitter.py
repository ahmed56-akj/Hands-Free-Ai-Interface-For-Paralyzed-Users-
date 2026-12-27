import re
from typing import List, Optional

SPLIT_CONJUNCTIONS = [
    r"\s+and\s+then\s+",
    r"\s+and\s+",
    r"\s+then\s+",
    r"\s+after\s+that\s+",
]

TRAILING_CONJ_RE = re.compile(
    r"\s+(?:and(?:\s+then)?|then|after\s+that)\s*$",
    re.I,
)
LEADING_CONJ_RE = re.compile(
    r"^(?:and(?:\s+then)?|then|after\s+that)\s+",
    re.I,
)


def _clean_part(part: str) -> str:
    p = part.strip()
    p = LEADING_CONJ_RE.sub("", p).strip()
    p = TRAILING_CONJ_RE.sub("", p).strip()
    return p


def split_compound_command(sentence: str) -> Optional[List[str]]:
    """Splits a multi-action English sentence into ordered discrete parts.
    Example: 'open chrome, go to youtube and search python tutorial'
    -> ['open chrome', 'go to youtube', 'search python tutorial']
    Returns None if the sentence is not a valid multi-action sequence."""
    raw = sentence.strip()
    if not raw:
        return None

    # Protect typing / dictation commands (e.g. 'type hello and welcome')
    # Commas or conjunctions inside dictation are text payload, NOT command splits!
    m_start_type = re.match(
        r"^\s*(?:(?:in\s+)?(?:words\s+file|word\s+file|word|txt\s+file|text\s+file|file|notepad)\s+)?(?:please\s+)?(?:type|write|insert)\b",
        raw,
        re.I,
    )
    if m_start_type:
        return None

    # Protect typing command at tail ONLY if joined by a conjunction: '... and type Hello and Welcome'
    tail_type = None
    m_type = re.search(
        r"[\s,]((?:and(?:\s+then)?|then|after\s+that)\s+)((?:type|write|insert)\s+\S.*)$",
        raw,
        re.I,
    )
    if m_type and m_type.start() > 0:
        tail_type = m_type.group(2).strip()
        raw = raw[: m_type.start()].strip()
        raw = TRAILING_CONJ_RE.sub("", raw).strip()

    # Normalize punctuation and conjunctions to delimiter '|'
    norm = re.sub(r"[,;]+", " | ", raw)
    for conj in SPLIT_CONJUNCTIONS:
        norm = re.sub(conj, " | ", norm, flags=re.I)

    raw_parts = [p.strip() for p in norm.split("|") if p.strip()]
    if tail_type:
        raw_parts.append(tail_type)

    parts = [_clean_part(p) for p in raw_parts if _clean_part(p)]

    if len(parts) < 2 or len(parts) > 6:
        return None

    return parts
