"""Digit normalization for Arabic-script text.

Arabic text commonly writes digits as Arabic-Indic (U+0660-0669) or Extended
Arabic-Indic (U+06F0-06F9). Each is a single code point that maps to exactly
one ASCII digit, so translating them keeps every character offset identical
to the original string. That lets the detector match on ASCII digits and
still report spans that index straight into the user's original text.
"""

from __future__ import annotations

_DIGIT_TABLE = {
    **{0x0660 + i: str(i) for i in range(10)},
    **{0x06F0 + i: str(i) for i in range(10)},
}


def normalize_digits(text: str) -> str:
    return text.translate(_DIGIT_TABLE)
