import json

from screener import history

BEFORE, NOW = "2027-01-10 05:40", "2027-01-11 05:40"


def lot(price=100, *dates, id="a"):
    return {"id": id, "price": price, "rounds": [{"n": i + 1, "date": d} for i, d in enumerate(dates)]}


def kind(old, new):
    return (history.change(old, new, BEFORE, NOW) or {}).get("kind")


def test_each_kind_of_change():
    dates = "2027-01-10 14:00", "2027-01-20 14:00"
    assert history.change(lot(100, dates[1]), lot(60, dates[1]), BEFORE, NOW) == {"kind": "preco", "from": 100, "to": 60}
    assert kind(lot(100, *dates), lot(100, *dates)) == "segunda"
    assert kind(lot(100, *dates), lot(100, dates[1])) == "segunda", "some sites drop the date that passed"
    assert kind(lot(100, dates[0]), lot(100, "2027-02-01 14:00")) == "rodada"
    assert kind(lot(100), lot(100, "2027-02-01 14:00")) == "rodada"


def test_what_is_not_a_change():
    dates = "2027-01-15 14:00", "2027-01-20 14:00"
    assert kind(lot(100, *dates), lot(100, *dates)) is None
    assert kind(lot(100, *dates), lot(99.5, *dates)) is None
    assert kind(lot(100, *dates), lot(150, *dates)) is None, "dearer is not news"
    assert kind(lot(100, "2027-01-15 14:00"), lot(100, "2027-01-15 15:00")) is None, "only the hour"
    assert kind(lot(100, "2027-01-11"), lot(100, "2027-01-11")) is None, "a date without a time lasts the day"
    assert kind(lot(100, *dates), {"id": "a"}) is None


def test_a_price_falls_only_when_the_same_round_does():
    two = [{"n": 1, "date": "2027-02-01", "min": 100}, {"n": 2, "date": "2027-02-20", "min": 50}]
    old = {"id": "a", "price": 100, "price_round": 1, "rounds": two[:1], "sources": [{"name": "x"}]}
    learned = {"id": "a", "price": 50, "price_round": 2, "rounds": two, "sources": [{"name": "x"}]}
    assert kind(old, learned) is None, "the second round was there all along"
    cheaper = {**learned, "price": 40, "rounds": [two[0], {**two[1], "min": 40}]}
    assert history.change(learned, cheaper, BEFORE, NOW) == {"kind": "preco", "from": 50, "to": 40}
    assert kind(learned, {**cheaper, "sources": [{"name": "x"}, {"name": "y"}]}) is None, "another site, another price"
    assert kind(learned, {**cheaper, "flags": ["preco_divergente"]}) is None


def test_a_date_we_only_learned_is_not_new():
    first, later = "2027-01-15 14:00", "2027-02-01 14:00"
    assert kind(lot(100, first), lot(100, first, later)) is None, "the known date still stands"
    assert kind(lot(100, first), lot(100, later)) == "rodada", "postponed"
    for old, new in (({"flags": ["data_divergente"]}, {}), ({}, {"flags": ["data_divergente"]})):
        assert kind({**lot(100, first), **old}, {**lot(100, later), **new}) is None, "its sites disagree"


def test_nothing_is_compared_on_the_first_day_or_after_a_new_reading():
    old = {"updated": "2027-01-10T08:40:00Z", "listings": [lot(100)]}
    new = {"updated": "2027-01-11T08:40:00Z", "listings": [lot(50)]}
    told = {"id": "a", "date": "2027-01-10", "kind": "rodada"}
    run = lambda **log: history.update(old, new, {"reading": history.READING, **log})["changes"]  # noqa: E731
    assert run(since="2027-01-11") == []
    assert [c["kind"] for c in run(since="2027-01-10", changes=[told])] == ["preco"], "told on the first day: dropped"
    assert run(since="2027-01-09", reading=history.READING - 1, changes=[told]) == [told], "a new reading: only the old news"


def test_a_damaged_log_entry_is_dropped():
    new = {"updated": "2027-01-11T08:40:00Z", "listings": [lot(50)]}
    assert history.update({}, new, {"since": "x", "changes": [{"id": "a"}, None, "?"]})["changes"] == []
    for since in (None, 5, "x", "2030-01-01"):
        assert history.update({}, new, {"since": since, "changes": None}) == {"since": "2027-01-11", "reading": history.READING, "changes": []}


def test_the_log_keeps_eight_days_of_open_listings(tmp_path):
    old, new = tmp_path / "old", tmp_path / "new"
    old.mkdir(), new.mkdir()
    write = lambda folder, name, data: (folder / name).write_text(json.dumps(data), encoding="utf-8")  # noqa: E731
    write(new, "leiloes.json", {"updated": "2027-01-11T08:40:00+00:00", "listings": [lot(50), lot(9, id="b")]})
    write(old, "leiloes.json", {"updated": "2027-01-10T08:40:00+00:00", "listings": [lot(100)]})
    history.main(old, new)  # the first run with this step
    assert json.loads((new / history.NAME).read_text()) == {"since": "2027-01-11", "reading": history.READING, "changes": []}

    write(old, "leiloes.json", {"updated": "2027-01-10T08:40:00+00:00", "listings": [lot(100), lot(9, id="gone")]})
    log = [{"id": "b", "date": "2027-01-04", "kind": "rodada"}, {"id": "b", "date": "2027-01-03", "kind": "rodada"},
           {"id": "gone", "date": "2027-01-10", "kind": "rodada"}]
    write(old, history.NAME, {"since": "2027-01-01", "reading": history.READING, "changes": log})
    history.main(old, new)
    assert json.loads((new / history.NAME).read_text()) == {"since": "2027-01-01", "reading": history.READING, "changes": [
        log[0], {"id": "a", "date": "2027-01-11", "kind": "preco", "from": 100, "to": 50}]}


def test_the_day_is_the_one_in_rio():
    assert history.local("2027-01-11T01:00:00Z") == "2027-01-10 22:00"
