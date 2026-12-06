from pdpl_guard import detect, normalize_digits

from helpers import group4, make_id, make_sa_iban

NATIONAL_ID = make_id("1", "23456789")
IQAMA = make_id("2", "34567890")
ARABIC_INDIC = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")


def kinds(findings):
    return [f.kind for f in findings]


def test_normalize_preserves_length_and_maps_both_digit_sets():
    original = "٠١٢٣٤٥٦٧٨٩ ۰۱۲۳۴۵۶۷۸۹ abc"
    normalized = normalize_digits(original)
    assert normalized == "0123456789 0123456789 abc"
    assert len(normalized) == len(original)


def test_national_id_and_iqama_are_told_apart():
    findings = detect(f"citizen {NATIONAL_ID}, resident {IQAMA}")
    assert kinds(findings) == ["SA_NATIONAL_ID", "SA_IQAMA"]


def test_span_indexes_original_text_with_arabic_indic_digits():
    arabic_id = NATIONAL_ID.translate(ARABIC_INDIC)
    text = f"رقم الهوية: {arabic_id} شكرا"
    (finding,) = detect(text)
    assert finding.kind == "SA_NATIONAL_ID"
    assert text[finding.start : finding.end] == arabic_id == finding.text


def test_context_raises_confidence_and_min_confidence_filters():
    with_context = detect(f"رقم الهوية: {NATIONAL_ID}")
    bare = detect(f"reference {NATIONAL_ID} thanks")
    english_context = detect(f"My national ID is {NATIONAL_ID}")
    assert with_context[0].confidence == "high"
    assert english_context[0].confidence == "high"
    assert bare[0].confidence == "medium"
    assert detect(f"reference {NATIONAL_ID} thanks", min_confidence="high") == []


def test_id_with_bad_checksum_is_excluded_by_default_but_reported_as_low_on_request():
    bad_national = NATIONAL_ID[:-1] + str((int(NATIONAL_ID[-1]) + 1) % 10)
    bad_iqama = IQAMA[:-1] + str((int(IQAMA[-1]) + 1) % 10)
    assert detect(f"id {bad_national}") == []
    assert detect(f"id {bad_national}", min_confidence="medium") == []
    findings = detect(f"citizen {bad_national}, resident {bad_iqama}", min_confidence="low")
    assert kinds(findings) == ["SA_NATIONAL_ID", "SA_IQAMA"]
    assert {f.confidence for f in findings} == {"low"}


def test_bad_checksum_id_keeps_low_confidence_even_with_context():
    bad = NATIONAL_ID[:-1] + str((int(NATIONAL_ID[-1]) + 1) % 10)
    (finding,) = detect(f"رقم الهوية: {bad}", min_confidence="low")
    assert finding.confidence == "low"


def test_low_tier_does_not_report_numbers_with_the_wrong_shape():
    assert detect("ref 3087654321 and 108765432 and 10876543210", min_confidence="low") == []


def test_iban_with_and_without_spaces():
    iban = make_sa_iban()
    assert kinds(detect(f"Pay to {iban} today")) == ["SA_IBAN"]
    assert kinds(detect(f"الآيبان: {group4(iban)}")) == ["SA_IBAN"]


def test_iban_with_bad_checksum_is_not_reported():
    iban = make_sa_iban()
    corrupted = iban[:-1] + ("0" if iban[-1] != "0" else "1")
    assert detect(corrupted) == []


def test_digits_inside_an_iban_are_not_double_reported_as_ids():
    findings = detect(f"IBAN {make_sa_iban('80', '100000000000000000')}")
    assert kinds(findings) == ["SA_IBAN"]


def test_mobile_formats():
    cases = ["0501234567", "050 123 4567", "+966501234567", "+966 50 123 4567", "00966501234567"]
    for number in cases:
        findings = detect(f"call {number} now")
        assert kinds(findings) == ["SA_MOBILE"], number
        assert findings[0].text == number


def test_mobile_confidence_international_is_high_local_is_medium():
    assert detect("+966501234567")[0].confidence == "high"
    assert detect("0501234567")[0].confidence == "medium"


def test_arabic_indic_mobile():
    number = "0501234567".translate(ARABIC_INDIC)
    assert kinds(detect(f"جوال {number}")) == ["SA_MOBILE"]


def test_email_vat_and_card():
    text = "mail a.b@example.com, VAT 300000000000003, card 4111 1111 1111 1111"
    assert kinds(detect(text)) == ["EMAIL", "SA_VAT_NUMBER", "PAYMENT_CARD"]


def test_vat_context_is_high():
    assert detect("الرقم الضريبي 300000000000003")[0].confidence == "high"
    assert detect("number 300000000000003")[0].confidence == "medium"


def test_ordinary_numbers_are_left_alone():
    text = "Order 4829103847 total SAR 1,250.00 on 2026-12-06, qty 12"
    assert detect(text) == []


def test_kinds_filter():
    text = f"{NATIONAL_ID} and a@b.co"
    assert kinds(detect(text, kinds=["EMAIL"])) == ["EMAIL"]


def test_invalid_min_confidence_rejected():
    import pytest

    with pytest.raises(ValueError):
        detect("x", min_confidence="bogus")
