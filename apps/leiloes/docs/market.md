# Preços de referência por m²

De onde vem o `valor de mercado` da estimativa, e até onde dá para confiar nele.
Arquivo: `data/market.json` (só medianas, quartis e contagens; nunca vendas individuais). Código: `screener/market_build.py` (monta a tabela) e
`screener/market.py` (escolhe o número de cada imóvel).

## Fontes, em ordem de preferência

| Fonte | O que é | Onde vale | Referência atual | Tipo de preço |
|---|---|---|---|---|
| [ITBI da Prefeitura do Rio](https://fazenda.prefeitura.rio/itbi-valores-medios-por-m2-de-transacoes-imobiliarias-por-trecho-de-logradouro/) | Uma linha por transferência registrada: bairro, tipo, área e valor declarado | Cidade do Rio, por bairro; apartamento e casa também por rua e tamanho | 12 meses até outubro/2026 | **venda** (`transaction`) |
| [A Corrida dos Bairros](https://acorridadosbairros.com.br/metodologia/) | Medianas de anúncios por bairro e tipo, com a contagem. Licença [CC BY 4.0](https://acorridadosbairros.com.br/termos/) | Niterói, São Gonçalo, Nova Iguaçu, Duque de Caxias, Belford Roxo, Mesquita, Maricá; no Rio só onde o ITBI não tem número | dezembro/2026 | **anúncio** (`asking`) |
| [Índice FipeZAP](https://downloads.fipe.org.br/indices/fipezap/fipezap-202611-residencial-venda.pdf) | Preço médio de anúncios de apartamentos; não informa quantos | 10 bairros do Rio e Niterói (cidade). Entra por último: serve de conferência | novembro/2026 | anúncio |

## Como o número é escolhido

1. Mesmo tipo de imóvel, sempre. Preço de apartamento não é usado para casa, terreno ou loja. Sem número do tipo
   certo, o imóvel fica **sem estimativa**.
2. Apartamento e casa na cidade do Rio, com número do ITBI no bairro, usam o primeiro grupo que tiver **pelo menos
   8 vendas**:
   1. mesma rua (no mesmo bairro) e mesma faixa de tamanho (`level: rua`);
   2. mesma rua, qualquer tamanho (`level: rua`);
   3. mesmo bairro e mesma faixa de tamanho (`level: faixa`);
   4. o bairro (`level: bairro`).

   Faixas: até 45 m², 45–70, 70–100, 100–150, 150–220 e acima de 220 m².
3. Os demais tipos e cidades usam o bairro. Fora da capital, se o bairro não tem número, vale a mediana da cidade
   (`level: cidade`, a confiança cai). Na cidade do Rio não há essa saída: os bairros são diferentes demais.
4. Só entram medianas de bairro com pelo menos 5 imóveis; de rua e de faixa, pelo menos 8.

### A rua

O endereço do anúncio e o `logradouro` do ITBI são postos na mesma forma: sem acentos, sem o número, tipo de via e
títulos com a mesma abreviação (`Av.`/`AVN`, `Professor`/`PROF`, `Nossa Senhora`/`N/S`), sem "de/da/do", sem as
notas entre parênteses. Só vale igualdade exata depois disso: nada de aproximação. Rua que não bate fica com o
preço da faixa ou do bairro (`screener/streets.py`).

Na lista de dezembro/2026, dos 2.543 apartamentos e casas na cidade do Rio: 83% têm uma rua que existe no ITBI, 77%
no mesmo bairro, e 63% (1.602) têm pelo menos 8 vendas na rua e recebem o preço dela. Os que não batem são em
geral ruas "projetadas" e condomínios novos, ou grafias diferentes, que não tentamos adivinhar.

### Por que este método (backtest)

Cada método é montado só com as vendas **anteriores** a uma janela de 3 meses e avaliado nas vendas dentro dela.
Apartamentos e casas; "erro" é o erro absoluto percentual mediano, "±20%" a fração das vendas em que a previsão
ficou a até 20% do valor declarado. O método foi escolhido em maio–julho/2026; a tabela é agosto–outubro/2026,
erro / ±20%:

| Método | Todos (11.554) | Apartamento (10.112) | Casa (1.442) | Bairros caros (2.514) | Acima de 150 m² (1.481) |
|---|---|---|---|---|---|
| Bairro (antes) | 22,4% / 45,6% | 21,3% / 47,4% | 32,3% / 32,7% | 21,7% / 46,3% | 28,7% / 36,3% |
| Rua, senão bairro | 18,2% / 53,9% | 16,9% / 56,8% | 31,7% / 33,8% | 17,6% / 55,6% | 24,2% / 43,3% |
| Faixa de tamanho, senão bairro | 20,2% / 49,7% | 19,2% / 51,6% | 29,7% / 35,9% | 18,6% / 52,5% | 23,3% / 44,0% |
| Rua, faixa, bairro | 17,9% / 54,5% | 16,9% / 57,1% | 30,2% / 36,3% | 17,6% / 55,5% | 23,1% / 45,4% |
| Mistura ponderada de rua e faixa | 18,0% / 54,4% | 16,9% / 57,0% | 30,1% / 36,0% | 17,2% / 56,0% | 22,8% / 45,4% |
| **Rua e faixa, rua, faixa, bairro** | **17,0% / 57,0%** | **16,1% / 60,0%** | **30,2% / 36,2%** | **16,1% / 59,3%** | **22,5% / 46,0%** |

Bairros caros: Leblon, Ipanema, Barra da Tijuca, Lagoa, Gávea, São Conrado, Jardim Botânico e Copacabana. A janela
de escolha deu o mesmo ordenamento (bairro 22,6%; escolhido 17,0%). A mistura ponderada não ganha nada e é menos
clara. Exigir 5 ou 8 vendas dá quase o mesmo erro; ficou 8. Sala e loja não mudam: a rua não ajudou de forma
consistente.

**O que o backtest não resolve:** mesmo no melhor método, metade das previsões erra mais de 17%, e em casas mais
de 30%. O preço é uma referência de triagem.

A dispersão do grupo prevê o erro: no quarto de vendas com `(p75 − p25) / mediana` mais baixo o erro mediano é
12%, no mais alto (acima de 0,49) é 27%. Por isso acima de 0,5 a confiança não passa de média. Já o número de
vendas não prevê (cerca de 17% com 8 ou com 100).

Para repetir (cerca de 10 segundos):

```
uv run --with openpyxl python -m screener.market_backtest data/cache/market/ITBI_*.xlsx
```

Junto com o preço vão dois sinais que só baixam a confiança (ver [estimate.md](estimate.md)):

- `area`: tamanho típico (mediana, m²) dos imóveis da amostra. No ITBI é a do próprio grupo. Na fonte de anúncios,
  apartamento traz a do bairro; casa e terreno só têm a da cidade, calculada por faixas, e usamos essa. O FipeZAP
  não informa.
- `units`: quantos imóveis da lista atual estão no mesmo número da mesma rua, quando são 5 ou mais.

## Como o ITBI é calculado

- Só transferências de 100% do imóvel, com valor por m² dentro de uma faixa plausível.
- Mediana dos 12 meses mais recentes. Bairro com menos de 5 vendas nesse prazo usa tudo desde janeiro/2025
  (o campo `months` da entrada diz quantos meses).
- Comercial junta salas, lojas e sobrelojas.
- Terreno: ficam de fora lotes que aparecem vendidos várias vezes (são prédios vendidos em frações) e bairros em
  que os preços variam demais (o quartil de cima passa de 4 vezes o de baixo).

## Venda x anúncio

O ITBI mostra o que foi declarado como pago; os outros mostram o que se pede. Na estimativa, o desconto de
negociação é aplicado só aos preços de anúncio. Para referência, nos apartamentos a mediana do ITBI fica de 11%
a 23% abaixo da média FipeZAP nos mesmos bairros (Leblon R$ 22.368 x R$ 28.985; Tijuca R$ 6.000 x R$ 7.090).
Parte disso é desconto de negociação, parte é diferença de amostra e de medida de área.

## Limites

- A área do ITBI é a do cadastro do IPTU, que não é exatamente a área privativa do anúncio ou da matrícula.
- É o valor declarado pelo comprador.
- Nenhum grupo vê vista, andar, estado de conservação nem condomínio. Na mesma rua e faixa, um frente mar e um
  fundos recebem o mesmo preço por m².
- A rua inteira conta junto, mesmo quando é longa e muda de padrão.
- A faixa compara a área privativa do anúncio com a área do cadastro do IPTU, que não são iguais.
- O ITBI inclui arrematações e transferências abaixo do mercado, e não diz quais são. Nas medianas o efeito puxa um
  pouco para baixo; no backtest a previsão mediana ficou 2% a 4% abaixo do declarado (4% acima nos imóveis grandes).
  O backtest mede o quanto se prevê o **valor declarado**, não o preço de um mercado sem esses casos.
- Terreno e comercial variam muito; a confiança nunca é alta.
- Medianas de anúncios podem ter anúncio repetido e não são auditadas.
- **Sem número:** Itaboraí, Campos dos Goytacazes, Itaguaí, Magé, Queimados, Nilópolis, São João de Meriti, a
  Região dos Lagos (menos Maricá), a serra e o interior. Não achamos tabela publicada confiável para eles.
- Imóvel rural e "outro" nunca têm número.
- Na lista da Caixa baixada em dezembro/2026, cerca de 83% dos apartamentos, casas, terrenos e lojas têm preço de
  referência.

## Fontes não usadas

- Sites de preço que proíbem robôs de IA no `robots.txt` (por exemplo tudodeimovel.com.br).
- Páginas sem metodologia, contagem ou licença.
- Portais de anúncios: não coletamos anúncios individuais.

## Atualizar

Não roda na atualização diária. Uma vez por mês, em `apps/leiloes`:

```
uv run --with openpyxl --with pdfplumber python -m screener.market_build
```

Depois confira o resultado (`git diff --stat`, testes) antes de commitar. `--fipezap-month AAAAMM` escolhe o
informe FipeZAP. Os arquivos baixados ficam em `data/cache/` (fora do git).
