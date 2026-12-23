# Preços de referência por m²

De onde vem o `valor de mercado` da estimativa, e até onde dá para confiar nele.
Arquivo: `data/market.json` (só medianas e contagens). Código: `screener/market_build.py` (monta a tabela) e
`screener/market.py` (escolhe o número de cada imóvel).

## Fontes, em ordem de preferência

| Fonte | O que é | Onde vale | Referência atual | Tipo de preço |
|---|---|---|---|---|
| [ITBI da Prefeitura do Rio](https://fazenda.prefeitura.rio/itbi-valores-medios-por-m2-de-transacoes-imobiliarias-por-trecho-de-logradouro/) | Uma linha por transferência registrada: bairro, tipo, área e valor declarado | Cidade do Rio, por bairro | 12 meses até outubro/2026 | **venda** (`transaction`) |
| [A Corrida dos Bairros](https://acorridadosbairros.com.br/metodologia/) | Medianas de anúncios por bairro e tipo, com a contagem. Licença [CC BY 4.0](https://acorridadosbairros.com.br/termos/) | Niterói, São Gonçalo, Nova Iguaçu, Duque de Caxias, Belford Roxo, Mesquita, Maricá; no Rio só onde o ITBI não tem número | dezembro/2026 | **anúncio** (`asking`) |
| [Índice FipeZAP](https://downloads.fipe.org.br/indices/fipezap/fipezap-202611-residencial-venda.pdf) | Preço médio de anúncios de apartamentos; não informa quantos | 10 bairros do Rio e Niterói (cidade). Entra por último: serve de conferência | novembro/2026 | anúncio |

## Como o número é escolhido

1. Mesmo tipo de imóvel, sempre. Preço de apartamento não é usado para casa, terreno ou loja. Sem número do tipo
   certo, o imóvel fica **sem estimativa**.
2. Primeiro o bairro. Fora da capital, se o bairro não tem número, vale a mediana da cidade (`level: cidade`, a
   confiança cai). Na cidade do Rio não há essa saída: os bairros são diferentes demais entre si.
3. Só entram medianas com pelo menos 5 imóveis.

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
- É o valor declarado pelo comprador, e inclui vendas abaixo do mercado (entre parentes, leilões).
- A mediana do bairro não vê rua, vista, andar, estado de conservação nem condomínio. Uma cobertura de frente
  para o mar e um conjugado de fundos recebem o mesmo preço por m².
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
