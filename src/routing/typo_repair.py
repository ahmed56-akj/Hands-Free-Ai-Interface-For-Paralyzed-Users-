import re

# Common English phonetic typo repairs from STT
STT_TYPO_MAP = {
    "crom": "chrome",
    "chorme": "chrome",
    "crhome": "chrome",
    "chrom": "chrome",
    "gogle": "google",
    "youtub": "youtube",
    "utube": "youtube",
    "u tube": "youtube",
    "you tube": "youtube",
    "githup": "github",
    "gethub": "github",
    "opn": "open",
    "oepn": "open",
    "scrol": "scroll",
    "scrool": "scroll",
    "rite": "right",
    "foleder": "folder",
    "foldar": "folder",
    "creat": "create",
    "craete": "create",
    "notpad": "notepad",
    "vscod": "vscode",
    "vsa": "vs",
    "cosde": "code",
    "calulator": "calculator",
    "calculater": "calculator",
    "ofis": "office",
    "worde": "word",
    "pwoerpoint": "powerpoint",
    "pawerpoint": "powerpoint",
    "exel": "excel",
    "excl": "excel",
    "serch": "search",
    "srch": "search",
}

PHRASE_TYPOS = {
    "vsa cosde": "vs code",
    "vsa code": "vs code",
    "vs cosde": "vs code",
    "v s code": "vs code",
    "wps ofis": "wps office",
}

# English polite fillers
FILLER_WORDS = {
    "please", "plz", "can", "you", "could", "kindly", "hey",
    "ok", "okay", "to", "the",
}


def normalize_spoken_text(text: str) -> str:
    """Normalizes whitespace and lowercases for pattern matching while preserving punctuation needed for parameters."""
    clean = re.sub(r"[^\w\s.\-]", " ", text.lower())
    clean = re.sub(r"\s+", " ", clean).strip()
    return clean


def repair_stt_typos(text: str) -> str:
    """Repairs common phonetically confused English STT transcription mistakes."""
    norm = normalize_spoken_text(text)
    for p_from, p_to in PHRASE_TYPOS.items():
        norm = re.sub(rf"\b{re.escape(p_from)}\b", p_to, norm)
    words = norm.split()
    repaired = [STT_TYPO_MAP.get(w, w) for w in words]
    return " ".join(repaired)
