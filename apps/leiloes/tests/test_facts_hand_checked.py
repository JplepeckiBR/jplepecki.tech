"""30 listings from 16 sites whose text was read by eye before the rules' answers were seen (24 December 2026).

`truth` is what the reader found; `not_read` names what the rules leave out on purpose or miss. A fact that is in
neither must not appear: a wrong number is worse than none. The excerpts carry no names. See docs/fields.md.
"""
import json
from pathlib import Path

import pytest

from screener import facts, fields
from screener.models import Listing

LISTINGS = json.loads((Path(__file__).parent / "fixtures" / "facts_hand_checked.json").read_text(encoding="utf-8"))
NAMES = ("bedrooms", "suites", "parking", *facts.NAMES)


def test_there_are_thirty():
    assert len(LISTINGS) == 30 and len({r["source"] for r in LISTINGS}) == 16


@pytest.mark.parametrize("case", LISTINGS, ids=[f"{i:02} {r['source']}" for i, r in enumerate(LISTINGS)])
def test_reads_what_a_person_read(case):
    x = fields.fill(Listing(source=case["source"], url=case["url"], title="", kind=case["kind"]), case["text"])
    read = {k: getattr(x, k) for k in NAMES if getattr(x, k)}
    assert read == {k: v for k, v in case["truth"].items() if k not in case.get("not_read", ())}
