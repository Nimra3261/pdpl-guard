from pdpl_guard.validators import (
    iban_check_digits,
    luhn_check_digit,
    luhn_valid,
    sa_iban_valid,
    saudi_id_kind,
    saudi_id_structure,
    vat_number_format_valid,
)

from helpers import make_id, make_sa_iban


def test_luhn_classic_example():
    assert luhn_valid("79927398713")
    assert not luhn_valid("79927398710")


def test_luhn_check_digit_round_trips():
    body = "123456789"
    assert luhn_valid(body + luhn_check_digit(body))


def test_published_registry_example_iban_is_valid():
    # Example string published for Saudi Arabia in the iban.com IBAN registry.
    assert sa_iban_valid("SA4420000001234567891234")


def test_generated_iban_valid_and_corruption_rejected():
    iban = make_sa_iban()
    assert sa_iban_valid(iban)
    flipped = iban[:-1] + ("0" if iban[-1] != "0" else "1")
    assert not sa_iban_valid(flipped)


def test_iban_wrong_country_or_length_rejected():
    assert not sa_iban_valid("GB82WEST12345698765432")
    assert not sa_iban_valid(make_sa_iban()[:-1])


def test_iban_check_digits_match_generated():
    assert make_sa_iban()[2:4] == iban_check_digits("SA", "80000000608010167519")


def test_saudi_id_kinds():
    assert saudi_id_kind(make_id("1", "00000000")) == "national_id"
    assert saudi_id_kind(make_id("2", "12345678")) == "iqama"


def test_saudi_id_rejects_bad_checksum_wrong_prefix_and_length():
    good = make_id("1", "23456789")
    bad = good[:-1] + str((int(good[-1]) + 1) % 10)
    assert saudi_id_kind(bad) is None
    assert saudi_id_kind(make_id("3", "23456789")) is None
    assert saudi_id_kind(good[:-1]) is None


def test_saudi_id_structure_ignores_the_checksum():
    good = make_id("1", "23456789")
    bad = good[:-1] + str((int(good[-1]) + 1) % 10)
    assert saudi_id_structure(bad) == "national_id"
    assert saudi_id_kind(bad) is None
    assert saudi_id_structure("2" + bad[1:]) == "iqama"
    assert saudi_id_structure("3" + bad[1:]) is None
    assert saudi_id_structure(bad[:-1]) is None


def test_vat_number_format():
    assert vat_number_format_valid("300000000000003")
    assert not vat_number_format_valid("400000000000003")
    assert not vat_number_format_valid("30000000000003")
