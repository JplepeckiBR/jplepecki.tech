from screener.http import Blocked, Missing
from screener.models import Listing
from screener.scrapers.common import drop_dead_ads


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


def test_only_a_page_that_is_gone_drops_a_lot():
    lots = _lots("gone", "refused", "slow", "there")
    site = Site({lots[0].url: Missing, lots[1].url: Blocked, lots[2].url: TimeoutError})
    kept, note = drop_dead_ads(site, lots)
    assert kept == lots[1:] and "partner.example" in note
    assert site.asked == [x.url for x in lots]


def test_many_missing_at_once_is_the_sites_fault():
    lots = _lots("a", "b", "c", "d")
    kept, note = drop_dead_ads(Site({x.url: Missing for x in lots}), lots)
    assert kept == lots and "mantidos" in note
