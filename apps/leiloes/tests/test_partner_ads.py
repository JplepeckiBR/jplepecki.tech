import json

from screener.http import Blocked, Missing
from screener.models import Listing
from screener import export
from screener.scrapers.common import mark_missing_ads


class Site:
    def __init__(self, answers):
        self.answers, self.asked = answers, []

    def get(self, url):
        self.asked.append(url)
        if error := self.answers.get(url):
            raise error(url)
        return "<html></html>"


def _lots(*paths):
    return [Listing(source="Portal Zuk", url=f"https://partner.example/{p}", title="t") for p in paths]


def test_only_a_page_that_is_gone_is_marked():
    lots = _lots("gone", "refused", "slow", "there")
    site = Site({lots[0].url: Missing, lots[1].url: Blocked, lots[2].url: TimeoutError})
    note = mark_missing_ads(site, lots)
    assert [x.ad_missing for x in lots] == [True, False, False, False] and "partner.example" in note
    assert site.asked == [x.url for x in lots]


def test_a_lot_is_left_out_only_when_two_runs_find_no_page(tmp_path):
    lots = _lots("gone", "there")
    lots[0].ad_missing = True
    kept, missing = export.confirm_missing(lots, tmp_path)
    assert kept == lots and missing == [lots[0].url]
    (tmp_path / export.COVERAGE).write_text(json.dumps({"missing_ads": missing}))
    kept, missing = export.confirm_missing(lots, tmp_path)
    assert kept == lots[1:] and missing == [lots[0].url]


def test_many_missing_at_once_is_the_sites_fault():
    lots = _lots("a", "b", "c", "d")
    note = mark_missing_ads(Site({x.url: Missing for x in lots}), lots)
    assert not any(x.ad_missing for x in lots) and "mantidos" in note
