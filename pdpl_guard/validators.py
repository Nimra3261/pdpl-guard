"""Checksum and format validators for Saudi identifiers.

These are *format* checks. Passing one means a string is shaped like the
identifier, not that it belongs to a real person or account.
"""

from __future__ import annotations

import re
from typing import Optional

_SEPARATORS = re.compile(r"[  -]")


def _ascii_digits(value: str) -> bool:
    return value.isascii() and value.isdigit()


def luhn_valid(digits: str) -> bool:
    if len(digits) < 2 or not _ascii_digits(digits):
        return False
    total = 0
    for i, ch in enumerate(reversed(digits)):
        d = ord(ch) - 48
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def luhn_check_digit(body: str) -> str:
    """The digit to append to `body` so the whole string passes luhn_valid."""
    total = 0
    for i, ch in enumerate(reversed(body)):
        d = ord(ch) - 48
        if i % 2 == 0:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return str((10 - total % 10) % 10)


def saudi_id_kind(value: str) -> Optional[str]:
    """Classify a 10-digit Saudi ID: 'national_id' (leads with 1), 'iqama'
    (leads with 2), or None. Applies the Luhn checksum commonly implemented
    for these numbers; about 1 in 10 random 10-digit numbers passes it by
    chance, which is why detections carry a confidence level."""
    if len(value) != 10 or not _ascii_digits(value) or not luhn_valid(value):
        return None
    if value[0] == "1":
        return "national_id"
    if value[0] == "2":
        return "iqama"
    return None


def _iban_to_int(s: str) -> int:
    return int("".join(str(int(c, 36)) for c in s))


def iban_check_digits(country: str, bban: str) -> str:
    rearranged = bban.upper() + country.upper() + "00"
    return f"{98 - _iban_to_int(rearranged) % 97:02d}"


def sa_iban_valid(value: str) -> bool:
    """24 characters: SA + 2 check digits + 2-digit bank code + 18 alphanumerics,
    with a valid ISO 13616 mod-97 check."""
    s = _SEPARATORS.sub("", value).upper()
    if len(s) != 24 or not s.startswith("SA"):
        return False
    if not re.fullmatch(r"[0-9A-Z]+", s) or not s[2:6].isdigit():
        return False
    return _iban_to_int(s[4:] + s[:4]) % 97 == 1


def vat_number_format_valid(value: str) -> bool:
    """15 digits beginning and ending with 3. There is no checksum, so this
    is a weak signal on its own."""
    return len(value) == 15 and _ascii_digits(value) and value[0] == "3" and value[-1] == "3"
