import json
from pathlib import Path

from screener.scrapers import leiloesjudiciais

FIXTURES = Path(__file__).parent / "fixtures"


def test_item():
    item = json.loads((FIXTURES / "leiloesjudiciais_item.json").read_text(encoding="utf-8"))
    x = leiloesjudiciais.parse_item(item, "Rio Leilões", "https://www.rioleiloes.com.br")
    assert x.url.endswith("/leilao/index/leilao_id/1/lote/2")
    assert (x.price_1, x.price_2, x.date_1) == (487500, 243750, "2099-01-08 16:00")
    assert (x.kind, x.neighbourhood, x.bedrooms, x.area_total) == ("apartamento", "Andaraí", 2, 86)
    assert (x.occupancy, x.modality) == ("livre", "judicial")
    assert x.edital_url.endswith("edital.pdf") and x.registry_url.endswith("matricula.pdf")
