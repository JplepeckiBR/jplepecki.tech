# Preços de referência por m²

De onde vem o `valor de mercado` da estimativa, e até onde dá para confiar nele.
Arquivo: `data/market.json` (medianas, contagens e efeitos do modelo; nunca vendas individuais). Código: `screener/market_build.py` (monta a tabela),
`screener/market_model.py` (ajusta o modelo) e `screener/market.py` (escolhe o número de cada imóvel).

## Fontes, em ordem de preferência

| Fonte | O que é | Onde vale | Referência atual | Tipo de preço |
|---|---|---|---|---|
| [ITBI da Prefeitura do Rio](https://fazenda.prefeitura.rio/itbi-valores-medios-por-m2-de-transacoes-imobiliarias-por-trecho-de-logradouro/) | Uma linha por transferência registrada: bairro, tipo, área e valor declarado | Cidade do Rio, por bairro; apartamento e casa também por rua e tamanho | 12 meses até outubro/2026 | **venda** (`transaction`) |
| [A Corrida dos Bairros](https://acorridadosbairros.com.br/metodologia/) | Medianas de anúncios por bairro e tipo, com a contagem. Licença [CC BY 4.0](https://acorridadosbairros.com.br/termos/) | Niterói, São Gonçalo, Nova Iguaçu, Duque de Caxias, Belford Roxo, Mesquita, Maricá; no Rio só onde o ITBI não tem número | dezembro/2026 | **anúncio** (`asking`) |
| [Índice FipeZAP](https://downloads.fipe.org.br/indices/fipezap/fipezap-202611-residencial-venda.pdf) | Preço médio de anúncios de apartamentos; não informa quantos | 10 bairros do Rio e Niterói (cidade). Entra por último: serve de conferência | novembro/2026 | anúncio |

## Como o número é escolhido

1. Mesmo tipo de imóvel, sempre. Preço de apartamento não é usado para casa, terreno ou loja. Sem número do tipo
   certo, o imóvel fica **sem estimativa**.
2. Apartamento e casa na cidade do Rio usam o modelo de preços: bairro × tamanho × rua × prédio, cada um pesando
   conforme as vendas que tem. `level` diz o mais específico que entrou: `predio`, `rua` ou `bairro`. Método, erro por
   bairro e antes/depois: [market-value.md](market-value.md).
3. Os demais tipos e cidades usam a mediana do bairro. Fora da capital, se o bairro não tem número, vale a mediana da
   cidade (`level: cidade`). Na cidade do Rio não há essa saída: os bairros são diferentes demais.
4. Medianas de bairro pedem pelo menos 5 imóveis; ruas, trechos e prédios do modelo, pelo menos 3 vendas.

Nas medianas de bairro cada número de rua pesa no máximo 3 vendas, para um lançamento não ditar o preço. Linhas do ITBI
iguais em todas as colunas (mesma unidade, valor e mês; 265 linhas) contam uma vez.

### A rua

O endereço do anúncio e o `logradouro` do ITBI são postos na mesma forma: sem acentos, sem o número, tipo de via e
títulos com a mesma abreviação (`Av.`/`AVN`, `Professor`/`PROF`, `Nossa Senhora`/`N/S`), sem "de/da/do", sem as
notas entre parênteses. Só vale igualdade exata depois disso: nada de aproximação (`screener/streets.py`).

Junto com o preço vão:

- `err`, `err80`: erro mediano e erro que 4 em cada 5 não passam, em %, medidos em vendas que o modelo não viu;
- `ppm2_hood`, `x_street`, `x_building`: o preço do bairro neste tamanho e o que a rua e o prédio multiplicam;
- `hood`: o bairro usado, quando o registro coloca o endereço em outro;
- `area`: tamanho típico (mediana, m²) dos imóveis do bairro;
- `units`: quantos imóveis da lista atual estão no mesmo número da mesma rua, quando são 5 ou mais.

## Como o ITBI é calculado

- Só transferências de 100% do imóvel, com valor por m² dentro de uma faixa plausível.
- Linhas repetidas em todas as colunas contam uma vez.
- O modelo usa todas as vendas desde janeiro/2025, levadas ao último mês.
- Medianas de bairro: 12 meses mais recentes, ou tudo desde janeiro/2025 se houver menos de 5 (o campo `months` diz).
- Comercial junta salas, lojas e sobrelojas.
- Terreno: ficam de fora lotes que aparecem vendidos várias vezes (são prédios vendidos em frações) e bairros em
  que os preços variam demais (o quartil de cima passa de 4 vezes o de baixo).

## Venda x anúncio

O ITBI mostra o que foi declarado como pago; os outros mostram o que se pede. Na estimativa, o desconto de
negociação é aplicado só aos preços de anúncio. Para referência, nos apartamentos a mediana do ITBI fica de 17%
a 28% abaixo da média FipeZAP nos mesmos bairros (Leblon R$ 22.606 x R$ 28.985; Tijuca R$ 5.859 x R$ 7.090).
Parte disso é desconto de negociação, parte é diferença de amostra e de medida de área.

## Limites

- A área do ITBI é a do cadastro do IPTU. Em 1.110 apartamentos da Caixa com a mesma unidade no ITBI, as duas são iguais
  na mediana (razão 1,00).
- É o valor declarado pelo comprador.
- Nenhum grupo vê vista, andar, estado de conservação nem condomínio. No mesmo prédio ou rua, um frente mar e um
  fundos recebem o mesmo preço por m².
- Rua longa que muda de padrão é tratada em trechos de 200 números, se houver 3 vendas no trecho.
- O ITBI inclui arrematações e transferências abaixo do mercado, e não diz quais são. Nas medianas o efeito puxa para
  baixo; há prédios em que transferências a um terço do preço aparecem ao lado das vendas normais.
  O backtest mede o quanto se prevê o **valor declarado**, não o preço de um mercado sem esses casos.
- Terreno e comercial variam muito (erro mediano de 37% e 29%).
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
uv run --with openpyxl --with pdfplumber --with numpy python -m screener.market_build
```

Depois confira o resultado (`git diff --stat`, testes) antes de commitar. `--fipezap-month AAAAMM` escolhe o
informe FipeZAP. Os arquivos baixados ficam em `data/cache/` (fora do git).
