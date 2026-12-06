"""Find Saudi personal data in free text (Arabic, English, or mixed)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable, Optional

from .normalize import normalize_digits
from .validators import (
    luhn_valid,
    sa_iban_valid,
    saudi_id_kind,
    saudi_id_structure,
    vat_number_format_valid,
)

CONFIDENCE_RANK = {"low": 0, "medium": 1, "high": 2}

_SEP = r"[  -]"

_IBAN_RE = re.compile(rf"(?<![A-Za-z0-9])SA\d{{2}}(?:{_SEP}?[0-9A-Z]{{4}}){{5}}(?![A-Za-z0-9])", re.I)
_EMAIL_RE = re.compile(r"(?<![\w.%+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
_MOBILE_RE = re.compile(rf"(?<!\w)(?:(?:\+|00)966{_SEP}?5|05)\d{_SEP}?\d{{3}}{_SEP}?\d{{4}}(?!\d)")
_VAT_RE = re.compile(r"(?<!\d)3\d{13}3(?!\d)")
_CARD_RE = re.compile(rf"(?<!\d)\d(?:{_SEP}?\d){{12,18}}(?!\d)")
_ID_RE = re.compile(r"(?<!\d)[12]\d{9}(?!\d)")

# Words that, when they appear just before a number, make it much more likely
# to be what the checksum says it is.
_ID_CONTEXT = re.compile(
    r"\b(id|iqama|identity|national|residence|resident|civil)\b|هوية|الهوية|إقامة|الإقامة|اقامة|الاقامة|الوطنية|السجل المدني",
    re.I,
)
_VAT_CONTEXT = re.compile(r"\b(vat|tax|zatca)\b|ضريب|الضريبي|ضريبة", re.I)
_CONTEXT_WINDOW = 40


@dataclass(frozen=True)
class Finding:
    kind: str
    start: int
    end: int
    text: str
    confidence: str  # "high" or "medium"

    def to_dict(self) -> dict:
        return {
            "kind": self.kind,
            "start": self.start,
            "end": self.end,
            "text": self.text,
            "confidence": self.confidence,
        }


def _has_context(pattern: re.Pattern, text: str, start: int) -> bool:
    window = text[max(0, start - _CONTEXT_WINDOW) : start]
    return bool(pattern.search(window))


def _candidates(original: str, normalized: str) -> Iterable[tuple[int, Finding]]:
    """Yield (priority, finding). Lower priority number wins an overlap."""
    for m in _IBAN_RE.finditer(normalized):
        if sa_iban_valid(m.group()):
            yield 0, Finding("SA_IBAN", m.start(), m.end(), original[m.start() : m.end()], "high")

    for m in _EMAIL_RE.finditer(normalized):
        yield 1, Finding("EMAIL", m.start(), m.end(), original[m.start() : m.end()], "high")

    for m in _MOBILE_RE.finditer(normalized):
        international = not m.group().startswith("05")
        yield 2, Finding(
            "SA_MOBILE", m.start(), m.end(), original[m.start() : m.end()], "high" if international else "medium"
        )

    for m in _VAT_RE.finditer(normalized):
        if vat_number_format_valid(m.group()):
            conf = "high" if _has_context(_VAT_CONTEXT, normalized, m.start()) else "medium"
            yield 3, Finding("SA_VAT_NUMBER", m.start(), m.end(), original[m.start() : m.end()], conf)

    for m in _CARD_RE.finditer(normalized):
        digits = re.sub(_SEP, "", m.group())
        if 13 <= len(digits) <= 19 and luhn_valid(digits):
            yield 4, Finding("PAYMENT_CARD", m.start(), m.end(), original[m.start() : m.end()], "medium")

    for m in _ID_RE.finditer(normalized):
        kind = saudi_id_structure(m.group())
        if kind is None:
            continue
        if saudi_id_kind(m.group()) is None:
            # Right shape, failed checksum: kept as "low" so callers who would
            # rather over-redact than miss an ID can opt in.
            conf = "low"
        else:
            conf = "high" if _has_context(_ID_CONTEXT, normalized, m.start()) else "medium"
        label = "SA_NATIONAL_ID" if kind == "national_id" else "SA_IQAMA"
        yield 5, Finding(label, m.start(), m.end(), original[m.start() : m.end()], conf)


def detect(text: str, min_confidence: str = "medium", kinds: Optional[Iterable[str]] = None) -> list[Finding]:
    """Return non-overlapping findings in order of appearance.

    Spans index into `text` exactly as given, including when it uses
    Arabic-Indic digits. `min_confidence="high"` keeps only detections with
    strong evidence (a checksum plus context, or a mod-97 IBAN).
    `min_confidence="low"` also reports ID-shaped numbers that fail the
    checksum, for when missing an ID is worse than over-redacting."""
    if min_confidence not in CONFIDENCE_RANK:
        raise ValueError(f"min_confidence must be one of {sorted(CONFIDENCE_RANK)}")
    wanted = set(kinds) if kinds is not None else None
    normalized = normalize_digits(text)

    accepted: list[Finding] = []
    for _, finding in sorted(_candidates(text, normalized), key=lambda p: (p[0], p[1].start)):
        if CONFIDENCE_RANK[finding.confidence] < CONFIDENCE_RANK[min_confidence]:
            continue
        if wanted is not None and finding.kind not in wanted:
            continue
        if any(finding.start < a.end and a.start < finding.end for a in accepted):
            continue
        accepted.append(finding)
    return sorted(accepted, key=lambda f: f.start)
