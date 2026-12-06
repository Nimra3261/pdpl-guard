"""Builders for synthetic, checksum-valid identifiers. Nothing here is a
real person's data: every value is generated from a seed or fixed digits."""

from pdpl_guard.validators import iban_check_digits, luhn_check_digit


def make_id(first: str, body8: str) -> str:
    body9 = first + body8
    return body9 + luhn_check_digit(body9)


def make_sa_iban(bank2: str = "80", account18: str = "000000608010167519") -> str:
    bban = bank2 + account18
    return "SA" + iban_check_digits("SA", bban) + bban


def group4(iban: str) -> str:
    return " ".join(iban[i : i + 4] for i in range(0, len(iban), 4))
