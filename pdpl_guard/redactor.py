"""Replace detected personal data with placeholders, and put it back."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Iterable, Optional

from .detector import detect
from .normalize import normalize_digits

_VALUE_KEY_STRIP = re.compile(r"[  -]")


@dataclass
class RedactionResult:
    text: str
    # placeholder -> the original text it replaced. This is the sensitive
    # half of the round trip: keep it local and never send it to the LLM.
    mapping: dict[str, str] = field(default_factory=dict)


def _value_key(kind: str, text: str) -> str:
    return kind + ":" + _VALUE_KEY_STRIP.sub("", normalize_digits(text)).upper()


def redact(
    text: str,
    min_confidence: str = "medium",
    kinds: Optional[Iterable[str]] = None,
    _state: Optional[tuple[dict[str, str], dict[str, int]]] = None,
) -> RedactionResult:
    """Replace each finding with a placeholder like [SA_IBAN_1].

    The same value always gets the same placeholder (even if written once
    with ASCII digits and once with Arabic-Indic digits), so an LLM can still
    reason about "the same account" without ever seeing it."""
    key_to_placeholder, counters = _state if _state is not None else ({}, {})
    mapping: dict[str, str] = {}

    pieces: list[str] = []
    cursor = 0
    for f in detect(text, min_confidence=min_confidence, kinds=kinds):
        key = _value_key(f.kind, f.text)
        if key not in key_to_placeholder:
            counters[f.kind] = counters.get(f.kind, 0) + 1
            key_to_placeholder[key] = f"[{f.kind}_{counters[f.kind]}]"
        placeholder = key_to_placeholder[key]
        mapping.setdefault(placeholder, f.text)
        pieces.append(text[cursor : f.start])
        pieces.append(placeholder)
        cursor = f.end
    pieces.append(text[cursor:])
    return RedactionResult("".join(pieces), mapping)


def redact_messages(
    messages: list[dict],
    min_confidence: str = "medium",
    kinds: Optional[Iterable[str]] = None,
) -> tuple[list[dict], dict[str, str]]:
    """Redact the string `content` of chat messages ({'role', 'content'}),
    sharing one placeholder numbering across the whole conversation."""
    state: tuple[dict[str, str], dict[str, int]] = ({}, {})
    combined: dict[str, str] = {}
    out: list[dict] = []
    for msg in messages:
        content = msg.get("content")
        if isinstance(content, str):
            result = redact(content, min_confidence, kinds, _state=state)
            combined.update(result.mapping)
            out.append({**msg, "content": result.text})
        else:
            out.append(dict(msg))
    return out, combined


def restore(text: str, mapping: dict[str, str]) -> str:
    """Put original values back into model output that echoes placeholders."""
    for placeholder in sorted(mapping, key=len, reverse=True):
        text = text.replace(placeholder, mapping[placeholder])
    return text
