from pdpl_guard.cli import main

from helpers import make_id

NATIONAL_ID = make_id("1", "23456789")


def test_scan_never_prints_the_value_and_fail_flag_sets_exit_code(tmp_path, capsys):
    f = tmp_path / "prompt.txt"
    f.write_text(f"رقم الهوية {NATIONAL_ID}", encoding="utf-8")

    code = main(["scan", str(f), "--fail-on-findings"])
    out = capsys.readouterr()

    assert code == 1
    assert "SA_NATIONAL_ID" in out.out
    assert NATIONAL_ID not in out.out + out.err


def test_scan_clean_file_exits_zero(tmp_path, capsys):
    f = tmp_path / "clean.txt"
    f.write_text("hello world", encoding="utf-8")
    assert main(["scan", str(f), "--fail-on-findings"]) == 0


def test_scan_json_includes_offsets(tmp_path, capsys):
    f = tmp_path / "p.txt"
    f.write_text(f"id {NATIONAL_ID}", encoding="utf-8")
    main(["scan", str(f), "--json"])
    assert '"start": 3' in capsys.readouterr().out


def test_redact_prints_placeholder(tmp_path, capsys):
    f = tmp_path / "p.txt"
    f.write_text(f"id {NATIONAL_ID}", encoding="utf-8")
    assert main(["redact", str(f)]) == 0
    assert capsys.readouterr().out == "id [SA_NATIONAL_ID_1]"
