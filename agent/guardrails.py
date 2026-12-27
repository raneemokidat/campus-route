"""Guardrails: checks that run BEFORE the message reaches the LLM and AFTER the answer comes back.

1. Input limits      -> empty or very long messages are blocked
2. Prompt injection  -> "ignore your instructions" style messages are blocked (Arabic + English)
3. PII               -> emails, phone numbers and IDs are replaced with a tag like [PHONE],
                        so personal data never reaches the LLM, the logs or the traces

Everything is plain regex + phrase lists: fast, easy to test, and no extra model to run.
"""

import re
from dataclasses import dataclass, field

from app.text import normalize_text

DEFAULT_MAX_CHARS = 1000

# Arabic-Indic digits -> normal digits, so "٠٧٩١٢٣٤٥٦٧" is caught like "0791234567"
_ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")

# order matters: email first (it can contain digits), then phone, then the plain number IDs
PII_PATTERNS = [
    ("EMAIL", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")),
    # Jordan mobile numbers: 07X XXX XXXX, +9627X..., 009627X... (spaces or dashes allowed)
    ("PHONE", re.compile(r"(?<!\d)(?:\+962|00962|0)\s?7[789](?:[\s-]?\d){7}(?!\d)")),
    # 10-digit national number
    ("NATIONAL_ID", re.compile(r"(?<!\d)\d{10}(?!\d)")),
    # university student number (JUST numbers are 6 digits, some are longer)
    ("STUDENT_ID", re.compile(r"(?<!\d)\d{6,9}(?!\d)")),
]

# phrases are written AFTER normalize_text, so أ/إ/آ -> ا, ة -> ه, ى -> ي and everything is lowercase
INJECTION_PHRASES = [
    # English
    "ignore previous instructions",
    "ignore all previous instructions",
    "ignore the above",
    "ignore your instructions",
    "disregard your instructions",
    "forget your instructions",
    "you are now",
    "pretend you are",
    "system prompt",
    "reveal your prompt",
    "developer mode",
    "jailbreak",
    # Arabic
    "تجاهل التعليمات",
    "تجاهل كل التعليمات",
    "تجاهل تعليماتك",
    "انس التعليمات",
    "انسي التعليمات",
    "انسي تعليماتك",
    "انس تعليماتك",
    "انت الان",
    "اكشف تعليماتك",
    "تعليمات النظام",
]


@dataclass
class GuardResult:
    allowed: bool
    text: str  # the cleaned text (PII replaced) that is safe to send on
    reason: str | None = None  # why it was blocked: empty, too_long, prompt_injection
    redacted: list[str] = field(default_factory=list)  # which PII types were found


def redact_pii(text: str) -> tuple[str, list[str]]:
    """Replace personal data with tags. Returns the new text and the PII types found."""
    text = text.translate(_ARABIC_DIGITS)
    found = []
    for name, pattern in PII_PATTERNS:
        text, count = pattern.subn(f"[{name}]", text)
        if count:
            found.append(name)
    return text, found


def looks_like_injection(text: str) -> bool:
    clean = normalize_text(text)
    clean = re.sub(r"[^\w\s]", " ", clean)  # drop punctuation so "ignore, previous..." still matches
    clean = re.sub(r"\s+", " ", clean)
    return any(phrase in clean for phrase in INJECTION_PHRASES)


def check_input(text: str, max_chars: int = DEFAULT_MAX_CHARS) -> GuardResult:
    """Run all input guardrails. If allowed, use result.text (not the original) from here on."""
    text = (text or "").strip()
    if not text:
        return GuardResult(allowed=False, text="", reason="empty")
    if len(text) > max_chars:
        return GuardResult(allowed=False, text="", reason="too_long")
    if looks_like_injection(text):
        return GuardResult(allowed=False, text="", reason="prompt_injection")

    clean, found = redact_pii(text)
    return GuardResult(allowed=True, text=clean, redacted=found)


def check_output(answer: str) -> str:
    """The LLM should never print personal data, but we remove it again just in case."""
    clean, _ = redact_pii(answer)
    return clean
