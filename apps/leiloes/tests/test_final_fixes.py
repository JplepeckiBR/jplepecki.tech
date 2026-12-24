"""General causes found by the last measurement on fresh listings (24/12/2026)."""
import pytest

from screener import export, fields, legal, text
from screener.models import Listing
from screener.scrapers.common import finish, photos


def _fold(s):
    return text.norm(s)


@pytest.mark.parametrize("said,flag", [
    ("Ação judicial - reintegração de posse - proc. Nº 0000001-11.2019.8.19.0028 em trâmite", "acao_judicial"),
    ("AÇÃO JUDICIAL - INDENIZATÓRIA - PROC. 0000002-22.2023.8.19.0037 EM TRÂMITE", "acao_judicial"),
    ("não sendo aceito lances inferiores a 50% do valor da avaliação atualizada pelos índices do TJRJ para a data da "
     "abertura do leilão", "avaliacao_atualizada"),
    ("IMÓVEL COM GRAVAME/PENHORA/ INDISPONIBILIDADE AVERBADA NA MATRÍCULA. REGULARIZAÇÃO POR CONTA DO ADQUIRENTE.",
     "indisponibilidade"),
    ("Direitos que os executados possuem sobre o apartamento nº 1", "direitos"),
    ("IMÓVEIS DEPREDADOS E APARENTEMENTE INVADIDOS", "posse_disputada"),
    ("tratar-se de uma área em que houve invasão dos fundos", "posse_disputada")])
def test_stated_warnings(said, flag):
    assert flag in fields.flags(said)


def test_a_supposed_invasion_is_no_warning():
    said = "Caso o imóvel esteja ocupado ou invadido, a desocupação corre por conta do arrematante."
    assert not legal.invaded(_fold(said)) and text.occupancy(said) == "desconhecido"


@pytest.mark.parametrize("said", [
    "sejam eles locados, arrendados, dados em comodato ou invadidos",
    "observado um prédio invadido por moradores a cerca de 200 metros",
    "AÇÃO JUDICIAL - RECUPERAÇÃO JUDICIAL - PROC. Nº 0000003-33.2021.8.19.0001 EM TRÂMITE"])
def test_general_terms_neighbours_and_the_sellers_own_suits_warn_nothing(said):
    assert not {"posse_disputada", "acao_judicial"} & set(fields.flags(said))


def test_the_notice_reader_sees_them_too():
    from screener import documents
    assert documents.occupancy("em razao da recusa do ocupante do imovel.") == "ocupado"
    assert documents.occupancy("os imoveis aparentemente invadidos.") == "ocupado"


def test_invaded_and_refused_entry_mean_occupied():
    assert text.occupancy("o imóvel está depredado e invadido") == "ocupado"
    assert text.occupancy("sem registros fotográficos, em razão da recusa do ocupante do imóvel") == "ocupado"


def test_a_listed_suit_is_not_the_sales_case():
    said = "b. AÇÃO JUDICIAL - INDENIZATÓRIA - PROC. 0000002-22.2023.8.19.0037 EM TRÂMITE"
    assert fields.case_number(said) == ""


def test_matricula_keeps_its_letter():
    assert fields.matricula("Matrícula nº 116799A Ofício: 8") == "116799-A"


@pytest.mark.parametrize("address,said,shown", [
    ("Av. Min. Edgard Romero", "localizada na Avenida Ministro Edgard Romero, nº 373, no bairro", "Av. Min. Edgard Romero, 373"),
    ("Rua Doutor Nilo Peçanha", "situado na Rua Nilo Peçanha, número 1170, inscrição", "Rua Doutor Nilo Peçanha, 1170"),
    ("Rua das Amostras", "Rua das Amostras no 5º andar", "Rua das Amostras"),
    ("Rua das Amostras", "Rua das Amostras, nº 1 e Rua das Amostras, nº 2", "Rua das Amostras")])
def test_the_house_number_the_text_states(address, said, shown):
    assert legal.stated_number(address, said) == shown


def test_the_old_street_name_does_not_cut_the_number_off():
    x = finish(Listing(source="t", url="u", title="t", address="Rua das Cravinas (Antiga Rua 304), 13"))
    assert x.address == "Rua das Cravinas, 13"


def test_kinds_of_whole_buildings():
    assert text.kind("Unidade Bancária em Madureira com 1.140m² de terreno") == "comercial"
    x = finish(Listing(source="t", url="u", title="Comercial", kind="comercial",
                       description="Imóvel Urbano Residencial, Prédio situado na Rua das Amostras"))
    assert x.kind == "casa"


def test_land_is_no_private_area():
    record = {"kind": "comercial", "area_private": 6400.0, "area_land": 6400.0, "area_total": 1528.87}
    export._check_areas(record)
    assert "area_private" not in record


def test_a_text_banner_is_no_photo():
    assert photos(["https://x.example/uploads/PREDIO-INFORMACOES-.jpg"]) == []
