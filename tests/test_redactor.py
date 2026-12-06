from pdpl_guard import redact, redact_messages, restore

from helpers import make_id, make_sa_iban

NATIONAL_ID = make_id("1", "23456789")
ARABIC_INDIC = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")


def test_redact_replaces_value_and_round_trips():
    text = f"My ID is {NATIONAL_ID} and my IBAN is {make_sa_iban()}."
    result = redact(text)
    assert NATIONAL_ID not in result.text
    assert make_sa_iban() not in result.text
    assert "[SA_NATIONAL_ID_1]" in result.text and "[SA_IBAN_1]" in result.text
    assert restore(result.text, result.mapping) == text


def test_same_value_gets_same_placeholder_even_across_digit_scripts():
    arabic = NATIONAL_ID.translate(ARABIC_INDIC)
    result = redact(f"id {NATIONAL_ID} ... again {arabic}")
    assert result.text.count("[SA_NATIONAL_ID_1]") == 2
    assert "[SA_NATIONAL_ID_2]" not in result.text


def test_distinct_values_get_distinct_placeholders():
    other = make_id("1", "98765432")
    result = redact(f"{NATIONAL_ID} vs {other}")
    assert "[SA_NATIONAL_ID_1]" in result.text and "[SA_NATIONAL_ID_2]" in result.text


def test_min_confidence_low_redacts_an_id_that_fails_the_checksum():
    bad = NATIONAL_ID[:-1] + str((int(NATIONAL_ID[-1]) + 1) % 10)
    text = f"My ID is {bad}"
    assert redact(text).text == text
    low = redact(text, min_confidence="low")
    assert low.text == "My ID is [SA_NATIONAL_ID_1]"
    assert restore(low.text, low.mapping) == text


def test_text_without_findings_is_unchanged():
    result = redact("nothing sensitive here, order 4829103847")
    assert result.text == "nothing sensitive here, order 4829103847"
    assert result.mapping == {}


def test_redact_messages_shares_numbering_across_the_conversation():
    messages = [
        {"role": "user", "content": f"My ID is {NATIONAL_ID}"},
        {"role": "assistant", "content": "Thanks."},
        {"role": "user", "content": f"Confirming {NATIONAL_ID} again"},
    ]
    redacted, mapping = redact_messages(messages)
    assert redacted[0]["content"] == "My ID is [SA_NATIONAL_ID_1]"
    assert redacted[2]["content"] == "Confirming [SA_NATIONAL_ID_1] again"
    assert redacted[1] == messages[1]
    assert mapping == {"[SA_NATIONAL_ID_1]": NATIONAL_ID}
    assert messages[0]["content"].endswith(NATIONAL_ID)


def test_redact_messages_leaves_non_string_content_alone():
    blocks = [{"role": "user", "content": [{"type": "text", "text": "hi"}]}]
    redacted, mapping = redact_messages(blocks)
    assert redacted == blocks and mapping == {}


def test_restore_handles_model_output_echoing_placeholders():
    result = redact(f"Account holder id {NATIONAL_ID}")
    model_reply = "I verified [SA_NATIONAL_ID_1] successfully."
    assert restore(model_reply, result.mapping) == f"I verified {NATIONAL_ID} successfully."
