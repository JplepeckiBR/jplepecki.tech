

def test_the_amount_under_execution_is_not_the_appraisal():
    body = ("o bem penhorado, descrito e avaliado conforme fls. 402. O Valor da execução é de R$ 5.312.501,60. "
            "Avaliação do imóvel: R$ 2.000.000,00")
    from screener.scrapers import sindicato

    assert [value for _, _, value in sindicato.split_properties(body)] == [2_000_000]
