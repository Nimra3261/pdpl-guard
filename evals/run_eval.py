"""Synthetic evaluation of pdpl-guard.

Builds labeled Arabic/English/mixed sentences around generated, checksum-valid
identifiers plus distractor numbers, runs detect(), and scores exact-span
matches per kind. Everything is synthetic and seeded, so this measures
whether the pipeline is internally consistent and robust to formatting (spaces,
Arabic-Indic digits, surrounding text). It does NOT measure recall on real
documents, which would need real labeled data this repo cannot contain.

It also measures the known weak spot honestly: random 10-digit numbers
starting with 1 or 2 pass the ID checksum about 10% of the time.

Usage: python evals/run_eval.py  (exits 1 if a threshold is missed)
"""

from __future__ import annotations

import random
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from helpers import group4, make_id, make_sa_iban  # noqa: E402

from pdpl_guard import detect  # noqa: E402

ARABIC_INDIC = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")
SEED = 7
N = 400

TEMPLATES = {
    "SA_NATIONAL_ID": ["My national ID is {v}.", "رقم الهوية: {v}", "ID {v} attached for verification", "الهوية الوطنية {v} للتحقق"],
    "SA_IQAMA": ["Iqama number {v}", "رقم الإقامة {v}", "resident id: {v}", "إقامة {v} سارية"],
    "SA_IBAN": ["Transfer to {v} please", "الآيبان: {v}", "IBAN {v}", "حول المبلغ إلى {v}"],
    "SA_MOBILE": ["Call me on {v}", "جوال {v}", "WhatsApp {v} anytime", "تواصل على {v}"],
    "SA_VAT_NUMBER": ["VAT number {v}", "الرقم الضريبي {v}", "tax id {v}"],
}

DISTRACTORS = [
    "Order {n} shipped on 2026-12-06 for SAR 1,250.00",
    "تم استلام الطلب رقم {n} بتاريخ 2026-12-06",
    "Invoice total 15% VAT = SAR 187.50",
    "Ticket #{n} was closed",
]


def rand_digits(rng: random.Random, n: int) -> str:
    return "".join(str(rng.randint(0, 9)) for _ in range(n))


def make_value(rng: random.Random, kind: str) -> str:
    if kind == "SA_NATIONAL_ID":
        return make_id("1", rand_digits(rng, 8))
    if kind == "SA_IQAMA":
        return make_id("2", rand_digits(rng, 8))
    if kind == "SA_IBAN":
        iban = make_sa_iban(rand_digits(rng, 2), rand_digits(rng, 18))
        return group4(iban) if rng.random() < 0.5 else iban
    if kind == "SA_MOBILE":
        local = "05" + rand_digits(rng, 8)
        return rng.choice([local, "+966" + local[1:], f"{local[:3]} {local[3:6]} {local[6:]}"])
    if kind == "SA_VAT_NUMBER":
        return "3" + rand_digits(rng, 13) + "3"
    raise ValueError(kind)


def main() -> int:
    rng = random.Random(SEED)
    tp: dict[str, int] = defaultdict(int)
    fp: dict[str, int] = defaultdict(int)
    fn: dict[str, int] = defaultdict(int)

    for _ in range(N):
        kind = rng.choice(list(TEMPLATES))
        value = make_value(rng, kind)
        if rng.random() < 0.4:
            value = value.translate(ARABIC_INDIC)
        text = rng.choice(TEMPLATES[kind]).format(v=value)
        found = {(f.kind, f.text) for f in detect(text)}
        if (kind, value) in found:
            tp[kind] += 1
        else:
            fn[kind] += 1
        for k, t in found - {(kind, value)}:
            fp[k] += 1

    for _ in range(N):
        if rng.random() < 0.5:
            number = "48" + rand_digits(rng, 8)
        else:
            valid = make_id(rng.choice("12"), rand_digits(rng, 8))
            number = valid[:-1] + str((int(valid[-1]) + 1 + rng.randint(0, 8)) % 10)
        text = rng.choice(DISTRACTORS).format(n=number)
        for f in detect(text):
            fp[f.kind] += 1

    ok = True
    print(f"{'kind':<16}{'precision':>10}{'recall':>9}{'support':>9}")
    for kind in TEMPLATES:
        p = tp[kind] / (tp[kind] + fp[kind]) if tp[kind] + fp[kind] else 1.0
        r = tp[kind] / (tp[kind] + fn[kind]) if tp[kind] + fn[kind] else 1.0
        print(f"{kind:<16}{p:>10.3f}{r:>9.3f}{tp[kind] + fn[kind]:>9}")
        if p < 0.98 or r < 0.98:
            ok = False

    # Known weak spot: how often does a random 10-digit number starting with
    # 1 or 2 get flagged, with and without requiring strong evidence?
    trials = 5000
    flagged = flagged_high = 0
    for _ in range(trials):
        n = rng.choice("12") + rand_digits(rng, 9)
        flagged += bool(detect(f"ref {n}"))
        flagged_high += bool(detect(f"ref {n}", min_confidence="high"))
    print(f"\nrandom 10-digit numbers starting 1/2 flagged: {flagged / trials:.1%} (default), "
          f"{flagged_high / trials:.1%} (high confidence only)")
    if flagged_high != 0:
        ok = False

    # IDs that fail the checksum: hidden by default, reported when the caller
    # opts in with min_confidence="low" (recall over precision).
    broken_default = broken_low = 0
    for _ in range(trials):
        valid = make_id(rng.choice("12"), rand_digits(rng, 8))
        broken = valid[:-1] + str((int(valid[-1]) + 1 + rng.randint(0, 8)) % 10)
        broken_default += bool(detect(f"id {broken}"))
        broken_low += bool(detect(f"id {broken}", min_confidence="low"))
    print(f"checksum-failing ID-shaped numbers flagged: {broken_default / trials:.1%} (default), "
          f"{broken_low / trials:.1%} (min_confidence=low)")
    if broken_default != 0 or broken_low != trials:
        ok = False

    print("\nPASS" if ok else "\nFAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
