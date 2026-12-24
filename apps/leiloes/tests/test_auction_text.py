from screener.scrapers.auction_text import drop_neighbours, split_labels


def test_text_helpers():
    assert "Fulano" not in drop_neighbours("Terreno de 200 m². Confronta nos fundos com Fulano. Casa nova.")
    assert split_labels("360,00m² Área construída: 398 m²") == "360,00m²; Área construída: 398 m²"
