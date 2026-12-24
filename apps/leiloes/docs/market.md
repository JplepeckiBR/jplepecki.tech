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
2. Apartamento e casa na cidade do Rio, com número do ITBI no bairro, usam o primeiro destes que existir (sempre
   com **pelo menos 8 vendas**):
   1. o próprio prédio, só apartamento (`level: predio`): mesma rua e mesmo número. Vale mesmo quando
      fica muito abaixo do bairro: ignorá-lo previa 2,2 vezes o que foi pago (66 vendas de agosto a outubro/2026);
   2. a rua e a faixa de tamanho, só apartamento (`level: rua`);
   3. a rua, qualquer tamanho, só apartamento (`level: rua`);
   4. o bairro e a faixa de tamanho (`level: faixa`);
   5. o bairro (`level: bairro`).

   Faixas: até 45 m², 45–70, 70–100, 100–150, 150–220 e acima de 220 m².
3. Os demais tipos e cidades usam o bairro. Fora da capital, se o bairro não tem número, vale a mediana da cidade
   (`level: cidade`, a confiança cai). Na cidade do Rio não há essa saída: os bairros são diferentes demais.
4. Medianas de bairro pedem pelo menos 5 imóveis; de prédio, rua e faixa, pelo menos 8.

### Um prédio não faz o preço da rua

Um lançamento vende centenas de unidades no mesmo número. Na Prudente de Morais, mais da metade das vendas de 12
meses é de um só prédio de estúdios, bem mais caro por m² que o resto da rua. Por isso, nas medianas de rua, faixa
e bairro:

- cada número de rua pesa **no máximo 3 vendas**, tenha quantas tiver (o `n` publicado continua sendo o de vendas);
- a rua só tem número com vendas em **pelo menos 3 números diferentes**;
- quando um prédio tem mais da metade das vendas do grupo, antes do limite, o grupo é marcado (`dominated`) e a
  confiança não passa de média.

Linhas do ITBI iguais em todas as colunas (mesma unidade, valor e mês; 265 linhas) contam uma vez.

### A rua

O endereço do anúncio e o `logradouro` do ITBI são postos na mesma forma: sem acentos, sem o número, tipo de via e
títulos com a mesma abreviação (`Av.`/`AVN`, `Professor`/`PROF`, `Nossa Senhora`/`N/S`), sem "de/da/do", sem as
notas entre parênteses. Só vale igualdade exata depois disso: nada de aproximação (`screener/streets.py`).

Na lista de dezembro/2026, dos 2.543 apartamentos e casas na cidade do Rio: 1.087 recebem o preço do prédio, 347 o
da rua, 942 o da faixa, 147 o do bairro e 20 ficam sem número.

### O que o backtest mostra

Cada método é montado só com as vendas **anteriores** a uma janela de 3 meses e avaliado nas vendas dentro dela. As
escolhas foram feitas em maio–julho/2026; as tabelas são agosto–outubro/2026. "Erro" é o erro absoluto percentual
mediano, "±20%" a fração das vendas em que a previsão ficou a até 20% do valor declarado.

Os recortes que se parecem com uma revenda em leilão são **(c)**, vendas em prédios com menos de 5 vendas, e
**(d)**, todas as vendas, com os prédios testados retirados do treino. Os recortes (a), todas, e (b), prédios com 5
vendas ou mais, são puxados por lançamentos, em que uma unidade prevê a outra.

Todos os bairros:

| Método | (c) outros prédios, 5.224 | (d) prédio nunca visto, 11.517 | (a) todas, 11.517 | (b) prédios ≥ 5, 6.293 |
|---|---|---|---|---|
| Bairro, sem limite (o que o site usava) | 23,4% / 43,9% | 24,7% / 41,2% | 22,4% / 45,7% | 21,5% / 47,2% |
| Rua e faixa, sem limite por prédio | 21,4% / 47,9% | 23,1% / 43,4% | 16,9% / 57,1% | 14,6% / 64,8% |
| Faixa, limite 3 | 20,6% / 48,9% | 23,9% / 43,0% | 21,3% / 47,4% | 21,7% / 46,1% |
| Rua, faixa, limite 3 | 20,2% / 49,7% | 23,8% / 42,6% | 19,2% / 52,0% | 18,3% / 53,9% |
| **Adotado: prédio, rua, faixa, limite 3** | **20,2% / 49,7%** | **23,8% / 42,6%** | **15,9% / 58,8%** | **12,6% / 66,3%** |

Bairros caros (Leblon, Ipanema, Barra da Tijuca, Lagoa, Gávea, São Conrado, Jardim Botânico, Copacabana):

| Método | (c) 1.126 | (d) 2.505 | (a) 2.505 | (b) 1.379 |
|---|---|---|---|---|
| Bairro, sem limite | 20,5% / 48,9% | 21,8% / 46,6% | 21,7% / 46,5% | 22,9% / 44,5% |
| Rua e faixa, sem limite | 18,3% / 54,2% | 19,2% / 51,8% | 16,1% / 59,7% | 14,6% / 64,2% |
| Faixa, limite 3 | 17,4% / 56,6% | 20,0% / 49,9% | 19,3% / 51,5% | 21,5% / 47,4% |
| **Adotado** | **17,4% / 56,1%** | **20,8% / 48,6%** | **15,5% / 61,3%** | **14,0% / 65,5%** |

O que isso quer dizer:

- **Para uma revenda, o ganho é pequeno**: de 23,4% para 20,2% de erro em (c), de 24,7% para 23,8% em (d). Metade
  das previsões ainda erra mais de 20%.
- Em (c) e (d), a rua quase não acrescenta nada à faixa de tamanho. Fica para apartamentos porque não atrapalha e
  ajuda quando o prédio tem vizinhos vendidos.
- Sem prédio conhecido (d), limitar o peso de cada prédio não melhora: a versão sem limite erra um pouco menos
  (23,1%). O limite é contra o erro grande de um lançamento ditar o preço da rua.
- O preço do prédio melhora muito (a) e (b): em vendas de prédios com 8 ou mais, o erro cai de cerca de 19% para
  10%. Parte disso é o lançamento prevendo o próprio lançamento; nos prédios com 8 a 11 vendas a queda é parecida.
- **Casas**: rua não ajudou em (c) e (d) e não é usada. O erro segue em torno de 30%.
- Limite de 1, 3, 5 ou 10 vendas por prédio e 3 ou 4 números por rua dão números próximos. Na janela de
  escolha, 4 números foi melhor por muito pouco (21,60% contra 21,65%); ficamos com 3, que dá preço a mais ruas.

A dispersão do grupo prevê o erro: em (c), no quarto com `(p75 − p25) / mediana` mais baixo o erro mediano é 16%,
no mais alto (acima de 0,53) é 27%. Por isso acima de 0,5 a confiança não passa de média.

Para repetir (cerca de 1 minuto):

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
- Linhas repetidas em todas as colunas contam uma vez.
- Mediana dos 12 meses mais recentes. Grupo com menos vendas que o mínimo nesse prazo (bairro: 5; prédio, rua e
  faixa: 8) usa tudo desde janeiro/2025; nas entradas de bairro, o campo `months` diz quantos meses.
- Em bairro, rua e faixa, cada número de rua pesa no máximo 3 vendas.
- Comercial junta salas, lojas e sobrelojas.
- Terreno: ficam de fora lotes que aparecem vendidos várias vezes (são prédios vendidos em frações) e bairros em
  que os preços variam demais (o quartil de cima passa de 4 vezes o de baixo).

## Venda x anúncio

O ITBI mostra o que foi declarado como pago; os outros mostram o que se pede. Na estimativa, o desconto de
negociação é aplicado só aos preços de anúncio. Para referência, nos apartamentos a mediana do ITBI fica de 17%
a 28% abaixo da média FipeZAP nos mesmos bairros (Leblon R$ 22.606 x R$ 28.985; Tijuca R$ 5.859 x R$ 7.090).
Parte disso é desconto de negociação, parte é diferença de amostra e de medida de área.

## Limites

- A área do ITBI é a do cadastro do IPTU, que não é exatamente a área privativa do anúncio ou da matrícula.
- É o valor declarado pelo comprador.
- Nenhum grupo vê vista, andar, estado de conservação nem condomínio. No mesmo prédio ou rua, um frente mar e um
  fundos recebem o mesmo preço por m².
- A rua inteira conta junto, mesmo quando é longa e muda de padrão.
- A faixa compara a área privativa do anúncio com a área do cadastro do IPTU, que não são iguais.
- O ITBI inclui arrematações e transferências abaixo do mercado, e não diz quais são. Nas medianas o efeito puxa para
  baixo; há prédios em que transferências a um terço do preço aparecem ao lado das vendas normais.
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
