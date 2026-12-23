"""The Caixa "Leilão SFI" table, and merging by Caixa's property number (streets and values only)."""
from screener import sfi
from screener.dedupe import dedupe, groups, leftovers
from screener.models import Listing
from screener.scrapers import degrau, nakakogue

NOW = "2026-12-23 10:00"
# Where each column of the notice starts.
LOT, ADDRESS, HOOD, TEXT, NUMBER, FIRST, SECOND, VALUE = 42, 146, 208, 258, 346, 413, 463, 513


def tsv(*lines) -> str:
    """`pdftotext -tsv` for lines given as [(column start, words), ...]."""
    out = []
    for top, line in enumerate(lines):
        for left, words in line:
            for word in words.split():
                width = 4.5 * len(word)
                out.append(f"5\t1\t0\t0\t0\t0\t{left}\t{100 + 11 * top}\t{width}\t9\t100\t{word}")
                left += width + 3
    return "\n".join(out)


NOTICE = tsv(
    [(42, "1º LEILÃO - DATA e HORÁRIO: 25 de janeiro de 2027, às 10:00h.")],
    [(42, "2º LEILÃO - DATA e HORÁRIO: 29 de janeiro de 2027, às 10:00h.")],
    [(42, "ESTADO: RJ")], [(42, "CIDADE: RIO DE JANEIRO")], [(65, "EMPREENDIMENTO ENDEREÇO")],
    [(LOT, "262"), (ADDRESS, "RUA DA"), (HOOD, "AGUA"), (TEXT, "APARTAMENTO,"), (NUMBER, "8555537832249"),
     (FIRST, "199.873,27"), (SECOND, "151.881,94"), (VALUE, "170.000,00")],
    [(ADDRESS, "PATRIA N."), (HOOD, "SANTA"), (TEXT, "44 M2 DE ÁREA")],
    [(ADDRESS, "80 APTO."), (TEXT, "PRIVATIVA, 2 QTS.")],
    [(ADDRESS, "508, BL 02"), (TEXT, "MATRÍCULA: 120784")],
    [(TEXT, "OFÍCIO: 6.")],
    [(42, "Alô CAIXA: 4004 0 104")], [(42, "texto do rodapé")],
)


def test_table_rows():
    (row,) = sfi.parse(NOTICE)
    assert (row.lot, row.number, row.state, row.city) == ("262", "8555537832249", "RJ", "RIO DE JANEIRO")
    assert row.address == "RUA DA PATRIA N. 80 APTO. 508, BL 02"
    assert row.neighbourhood == "AGUA SANTA"
    assert (row.price_1, row.price_2, row.appraisal) == (199873.27, 151881.94, 170000.0)
    assert (row.date_1, row.date_2) == ("2027-01-25 10:00", "2027-01-29 10:00")


def test_a_lot_is_tied_by_matricula_and_lot_number():
    rows = sfi.parse(NOTICE)
    assert sfi.find(rows, "120.784", "262") is rows[0]
    assert sfi.find(rows, "120784", "263") is None
    assert sfi.find(rows, "999", "262") is None


def test_nakakogue_lot_is_completed_from_the_notice():
    x = Listing("Nakakogue Leilões", "https://example.com/lotes/1#lote-262", "Apartamento - Rio de Janeiro/RJ",
                city="Rio de Janeiro", seller="Caixa", matricula="120784", appraisal=170000.0,
                price_1=199873.27, date_1="2027-01-25 10:00")
    assert nakakogue.complete([x], sfi.parse(NOTICE)) == 1
    assert x.bank_ref == "8555537832249"
    assert x.address.startswith("RUA DA PATRIA N. 80") and "508" in x.complement
    assert (x.area_private, x.bedrooms, x.date_2, x.price_2) == (44.0, 2, "2027-01-29 10:00", 151881.94)


def test_the_number_is_read_from_the_lot_code():
    page = ('<div class="dg-lote-titulo"><span class="dg-lote-nome-titulo-codigo">Cód do leilão: '
            '{}</span></div>')
    assert degrau.auction_code(page.format("<strong>CEF0058/0226/303 - 8787722261059</strong>")) == (
        "8787722261059", "")
    assert degrau.auction_code(page.format("02483/LOTE 060")) == ("", "60")


def listing(source, url, **kw):
    kw = {"city": "Rio de Janeiro", "address": "Rua Waldir José de Melo, 70"} | kw
    return Listing(source, f"https://example.com/{url}", "Apartamento", **kw)


def test_the_same_number_always_merges_and_gives_the_date():
    caixa = listing("Caixa", "u1", address="", city="Niterói", bank_ref="123", price_1=100.0)
    other = listing("PW Leilões", "u2", bank_ref="123", price_1=100.0, date_1="2027-01-11 10:00")
    opened, _ = dedupe([caixa, other], NOW)
    assert len(opened) == 1 and opened[0]["rounds"][0]["date"] == "2027-01-11 10:00"
    assert "bank_ref" not in opened[0]


def test_two_numbers_never_merge():
    a = listing("Caixa", "u1", complement="Apto 107", matricula="5", bank_ref="1")
    b = listing("PW Leilões", "u2", complement="Apto 107", matricula="5", bank_ref="2")
    assert len(groups([a, b])) == 2


def test_oswaldo_and_osvaldo_are_one_street_and_the_share_keeps_its_price():
    share = listing("Rafael Coutinho", "u1", address="Rua Oswaldo Cruz, 18", city="Niterói", matricula="28249",
                    share=20.0, price_1=135000.0, date_1="2027-01-07 08:00")
    other = listing("Grupo Lance", "u2", address="Rua Osvaldo Cruz, 18", city="Niterói", matricula="28249",
                    price_1=900000.0, date_1="2027-01-05 08:00")
    opened, _ = dedupe([other, share], NOW)
    assert len(opened) == 1 and opened[0]["price"] == 135000.0


def test_a_private_area_printed_as_total():
    a = listing("Rafael Coutinho", "u1", matricula="16610", area_private=17.82, area_total=38.51)
    b = listing("Grupo Lance", "u2", matricula="16610", area_total=17.0)
    assert len(groups([a, b])) == 1


def test_a_headline_without_a_street_does_not_split_a_matricula():
    a = listing("Rafael Coutinho", "u1", address="Avenida Adalberto Mendes, 235", matricula="16610")
    b = Listing("Grupo Lance", "https://example.com/u2", "Loja 17m² Centro Comercial", city="Rio de Janeiro",
                matricula="16610")
    assert len(groups([a, b])) == 1


def test_a_finished_lot_supplies_nothing_to_the_new_one():
    old = listing("Sindicato dos Leiloeiros RJ", "u1", matricula="54815", appraisal=9_500_000.0,
                  price_1=9_500_000.0, date_1="2026-11-30 12:20")
    new = listing("Sindicato dos Leiloeiros RJ", "u2", matricula="54815", date_1="2027-02-02 13:00")
    (record,), past = dedupe([old, new], NOW)
    assert not past and "appraisal" not in record and "price" not in record and len(record["sources"]) == 2


def test_disagreeing_dates_show_the_earliest_and_are_flagged():
    lots = [listing(source, f"u{day}", matricula="35775", price_1=580_000.0, date_1=f"2027-01-{day} 08:00")
            for source, day in (("Rafael Coutinho", "11"), ("Silva Leilões", "04"), ("Grupo Lance", "02"))]
    (record,), _ = dedupe(lots, NOW)
    assert record["rounds"][0]["date"] == "2027-01-02 08:00"
    assert record["flags"] == ["data_divergente"] and len(record["sources"]) == 3


def test_two_offers_of_one_room_by_one_auctioneer_stay_apart():
    a, b = (listing("Leilão Brasil", url, complement="Sala 504", matricula="23575", case_number=case,
                    price_1=price, date_1=date) for url, case, price, date in (
        ("u1", "0066961-85.2018.8.19.0001", 357_060.0, "2026-12-30 10:00"),
        ("u2", "0012345-11.2019.8.19.0001", 140_000.0, "2027-02-15 10:00")))
    opened, _ = dedupe([a, b], NOW)
    assert len(opened) == 2 and leftovers([r | {"id": str(i)} for i, r in enumerate(opened)]) == []
    one, lot = (listing("Destak Leilões", url, complement="Sala 1912", matricula="75683", appraisal=value)
                for url, value in (("u3", 121_419.0), ("u4", 334_012.0)))
    assert len(groups([one, lot])) == 2
