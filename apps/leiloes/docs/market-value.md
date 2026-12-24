# Valor de mercado: diagnóstico, método e erro medido

Data da medição: dezembro/2026. Vendas: ITBI da Prefeitura do Rio, janeiro/2025 a outubro/2026. Fontes e regras de
escolha: [market.md](market.md). O que a página faz com o número: [estimate.md](estimate.md).

## O que estava errado

Foram listados os 70 apartamentos e casas abertos nos 15 bairros de alto padrão, com o R$/m² usado, a fonte e a amostra.

| Problema | Exemplo | Efeito |
|---|---|---|
| A referência pulava de um nível para outro (prédio, rua, faixa, bairro), com mediana de 8 a 20 vendas | Delfim Moreira 54, 260 m²: R$ 53.704/m² pela rua (14 vendas); o bairro dá 22.606 | Valor de R$ 14,0 mi. |
| Prédio com menos de 8 vendas era ignorado | Francisco Sá 38, Teixeira de Melo 50 | Usava a faixa do bairro inteiro |
| Bairro errado no anúncio | Estrada da Gávea 681 está em São Conrado, não na Gávea | Preço de outro mercado |
| A avaliação só servia de teto (1,2 vez) | Souza Lima, Redentor, casas do Recreio | Quando ela era maior que a mediana, não contava |
| A confiança vinha de regras nossas, não de erro medido | "30 comparáveis = alta" | A palavra não dizia quanto se erra |
| Falta a área em 11 dos 70 anúncios | Epitácio Pessoa 2.664 | Continua "sem estimativa": sem área não há conta |

## Como é agora

**1. Um modelo só, no lugar dos degraus** (`screener/market_model.py`). O preço por m² de apartamento ou casa é

```
nível do tipo × bairro × tamanho × rua × trecho da rua (200 números) × prédio
```

calculado de uma vez sobre todas as vendas, levadas ao último mês. Cada efeito é encolhido em direção a 1 conforme
tem poucas vendas: três vendas num prédio mudam um pouco o preço, trinta mudam quase tudo. Vendas muito fora do
esperado (transferência a um terço do preço) pesam pouco. Prédio, rua ou trecho com menos de 3 vendas não é
publicado, então nenhuma venda individual aparece em `data/market.json` (de um trecho assim fica só o aviso de que
existe, sem preço).

O que o pedido inicial queria tratar à parte:

- **frente para o mar e primeira quadra**: saem do efeito da rua (Delfim Moreira ×1,8, Atlântica ×2,0, Pepê ×1,8);
- **faixa de tamanho**: inclinação contínua por bairro mais um ajuste por faixa;
- **casa e apartamento**: modelos com níveis e bairros separados;
- **condomínio**: entra pelo endereço (rua e número). O nome do condomínio não existe no ITBI;
- **cobertura**: testada e retirada. No ITBI o m² de cobertura sai pelo mesmo preço do resto do prédio (−0,6%).

**2. Endereço no bairro certo.** Se a rua tem vendas em dois bairros e nenhuma, no bairro do anúncio, no mesmo trecho
de 200 números, vale o bairro onde elas estão. A tela diz quando isso aconteceu.

**3. A avaliação entra com peso, não como teto.** O valor é a média geométrica entre as vendas e a avaliação:
metade para cada uma, ou 30% para a avaliação quando há vendas do próprio prédio. Medido em 949 imóveis da Caixa em
147 prédios com 5 vendas ou mais, escondendo esses prédios do modelo:

| Conta | Erro mediano | 4 em cada 5 até |
|---|--:|--:|
| Só o modelo | 22,1% | 45,7% |
| Só a avaliação | 15,9% | 33,3% |
| Metade cada | 19,1% | 33,1% |

A avaliação da Caixa fica em geral 10% abaixo das vendas. Só ela erraria menos aqui, mas esses são prédios populares
com muitas unidades avaliadas pelo mesmo banco. Das outras avaliações (juízo, leiloeiros) só 20 podiam ser testadas,
e nelas o peso menor foi melhor. Por isso ela não passa de metade.

**4. Desconto do preço pedido para o de venda.** Vendas do ITBI: nenhum, já é o valor pago. Anúncios (fora da
capital): 10%, ajustável; a pesquisa Raio-X FipeZAP dá 9% de média nacional.

**5. "Sem estimativa"** quando: falta área ou preço; não há referência do mesmo tipo; o erro mediano daquele bairro e
tipo passa de 35%; ou vendas e avaliação diferem mais de 2,2 vezes (uma das duas está errada para aquele imóvel).

## O teste

O modelo é montado só com vendas anteriores a uma janela de três meses e avaliado nas vendas dentro dela. As escolhas
foram feitas em maio–julho/2026. Os números abaixo são de **agosto–outubro/2026**, 11.521 vendas que ele não viu.
Erro = |previsto ÷ pago − 1|. "Método anterior" é o dos degraus.

| Recorte (erro mediano) | Mediana do bairro | Método anterior | Modelo |
|---|--:|--:|--:|
| Todas as vendas | 22,5% | 15,9% | **14,0%** |
| Prédios com menos de 5 vendas | 23,3% | 20,2% | **17,9%** |
| Prédio nunca visto | 22,5% | 23,8% | **22,3%** |
| 15 bairros, todas | 20,4% | 15,5%¹ | **13,1%** |
| 15 bairros, menos de 5 vendas | 19,6% | 17,4%¹ | **15,4%** |
| 15 bairros, prédio nunca visto | 20,4% | 20,8%¹ | **17,1%** |
| Casas, todas | 32,0% | 29,8% | **24,9%** |

¹ Medido nos 8 bairros mais caros, não nos 15.

**O ganho é real, mas não faz milagre**: num prédio que nunca vendeu, metade das estimativas ainda erra mais de 22% na
cidade e mais de 17% nos 15 bairros. Árvores de decisão (gradient boosting) sobre o modelo não melhoraram.

### Por bairro e tipo

Erro mediano / erro que 4 em cada 5 não passam, em %. Com menos de 10 vendas não há número.

| Bairro | Tipo | Vendas testadas | Só a mediana do bairro | Modelo | Modelo, prédio nunca visto |
|---|---|--:|--:|--:|--:|
| Leblon | apartamento | 206 | 18 / 33 | 14 / 26 | 15 / 29 |
| Leblon | casa | 1 | – | – | – |
| Ipanema | apartamento | 293 | 27 / 54 | 16 / 33 | 22 / 44 |
| Ipanema | casa | 1 | – | – | – |
| Lagoa | apartamento | 104 | 18 / 35 | 13 / 27 | 14 / 30 |
| Lagoa | casa | 1 | – | – | – |
| Gávea | apartamento | 94 | 24 / 44 | 10 / 21 | 24 / 36 |
| Gávea | casa | 8 | – | – | – |
| Jardim Botânico | apartamento | 60 | 19 / 37 | 15 / 26 | 21 / 33 |
| Jardim Botânico | casa | 12 | 31 / 65 | 30 / 57 | 25 / 58 |
| São Conrado | apartamento | 36 | 24 / 46 | 19 / 31 | 18 / 38 |
| São Conrado | casa | 2 | – | – | – |
| Joá | casa | 5 | – | – | – |
| Copacabana | apartamento | 838 | 21 / 42 | 15 / 27 | 15 / 29 |
| Copacabana | casa | 8 | – | – | – |
| Leme | apartamento | 52 | 15 / 42 | 19 / 33 | 19 / 36 |
| Urca | apartamento | 25 | 29 / 43 | 22 / 41 | 32 / 41 |
| Urca | casa | 1 | – | – | – |
| Botafogo | apartamento | 409 | 22 / 36 | 13 / 24 | 21 / 37 |
| Botafogo | casa | 16 | 25 / 38 | 18 / 26 | 24 / 33 |
| Flamengo | apartamento | 236 | 20 / 40 | 14 / 23 | 16 / 34 |
| Barra da Tijuca | apartamento | 759 | 22 / 41 | 11 / 24 | 19 / 37 |
| Barra da Tijuca | casa | 82 | 29 / 52 | 27 / 55 | 30 / 57 |
| Itanhangá | apartamento | 15 | 16 / 63 | 23 / 32 | 34 / 63 |
| Itanhangá | casa | 6 | – | – | – |
| Recreio dos Bandeirantes | apartamento | 636 | 14 / 29 | 10 / 24 | 12 / 26 |
| Recreio dos Bandeirantes | casa | 72 | 23 / 44 | 19 / 43 | 25 / 49 |

No Leme, na Urca e no Itanhangá o modelo não ganha da mediana do bairro, ou ganha só com vendas do próprio prédio.
São amostras pequenas (15 a 52 vendas), e a confiança mostrada lá já é menor por isso.

### A confiança é esse erro

Cada estimativa carrega o erro da sua classe, multiplicado pelo que o bairro costuma errar (`f`, `f_building` em
`data/market.json`; bairros com poucas vendas de teste ficam perto de 1).

| De onde vem o preço | Erro mediano | 4 em cada 5 até |
|---|--:|--:|
| Prédio com 5 vendas ou mais | 11% | 25% |
| Prédio com até 4 | 13% | 27% |
| Rua com 10 vendas ou mais | 19% | 37% |
| Bairro | 23% | 43% |
| Bairro de preços muito misturados | 36% | 55% |
| Apartamento acima de 300 m², com / sem vendas no prédio | 18% / 25% | 43% / 45% |
| O mesmo, nas ruas mais caras (rua ≥ 1,5 vez o bairro) | 26% / 37% | 48% / 55% |
| Casa | 26% | 54% |
| Comercial / terreno / garagem | 29% / 37% / 18% | 54% / 72% / 40% |
| Anúncios do bairro / da cidade (fora da capital) | 24% / 30%² | 45% / 50%² |

² Não há registro público de vendas para testar fora da capital: vem da comparação com avaliações.

- **Alta**: erro mediano até 13%. **Média**: até 22%. **Baixa**: até 35%. Acima disso não há número.
- **Apartamentos enormes na orla saem baratos demais**: acima de 300 m² nas ruas mais caras, o modelo fica 21% a 31%
  abaixo do pago (43 vendas nas duas janelas). O efeito da rua não cresce com o tamanho, e a amostra é pequena para
  ensinar isso ao modelo. Sem vendas no prédio e sem avaliação que concorde, não há estimativa.
- Avaliação que concorda (diferença até 42%) reduz o erro, exceto quando o preço já é do prédio. Avaliação distante
  aumenta.
- Estes erros por classe foram arredondados olhando as duas janelas, e não só maio–julho: o teste do rótulo abaixo não
  é totalmente cego. A diferença entre as janelas é de 1 a 4 pontos.
- O teste do rótulo: os fatores de bairro medidos em maio–julho, aplicados a agosto–outubro, em cinco grupos iguais.

| | Prometido | Medido |
|---|---|---|
| Prédio com vendas | 8, 10, 11, 13, 21% | 6,5, 9,2, 9,4, 13,7, 20,8% |
| Prédio nunca visto | 15, 18, 22, 25, 35% | 12,2, 18,4, 20,8, 28,8, 37,3% |

## Antes e depois nos 15 bairros

Lista de 23/12/2026, premissas padrão. Medianas dos imóveis com estimativa nos dois métodos. Erro medido em
agosto–outubro (coluna "Modelo" da tabela acima).

| Bairro | Abertos | Com estimativa | R$/m² antes | R$/m² depois | Lance máximo mediano antes | depois | Erro em apartamentos: bairro → modelo |
|---|--:|--:|--:|--:|--:|--:|---|
| Leblon | 4 | 2 | 53.704 | 40.114 | 7.533.202 | 5.433.998 | 18% → 14% |
| Ipanema | 5 | 4 | 22.911 | 30.623 | 1.451.682 | 1.391.533 | 27% → 16% |
| Lagoa | 2 | 1 | 16.515 | 19.121 | 1.669.818 | 1.973.598 | 18% → 13% |
| Gávea | 1 | 1 | 13.963 | 15.569 | 1.710.141 | 1.958.248 | 24% → 10% |
| Jardim Botânico | 0 | 0 | – | – | – | – | 19% → 15% |
| São Conrado | 0 | 0 | – | – | – | – | 24% → 19% |
| Joá | 0 | 0 | – | – | – | – | sem vendas para medir |
| Copacabana | 7 | 5 | 10.769 | 11.102 | 385.843 | 438.435 | 21% → 15% |
| Leme | 0 | 0 | – | – | – | – | 15% → 19% |
| Urca | 1 | 0 | – | – | – | – | 29% → 22% |
| Botafogo | 1 | 1 | 9.750 | 9.213 | 336.300 | 310.762 | 22% → 13% |
| Flamengo | 3 | 3 | 8.669 | 7.815 | 473.193 | 521.223 | 20% → 14% |
| Barra da Tijuca | 13 | 9 | 9.853 | 10.476 | 355.347 | 328.088 | 22% → 11% |
| Itanhangá | 13 | 11 | 4.250 | 4.423 | 42.581 | 47.942 | 16% → 23% |
| Recreio dos Bandeirantes | 20 | 19 | 7.200 | 7.482 | 203.706 | 189.002 | 14% → 10% |

Onde há um ou dois imóveis, a mediana é o próprio imóvel. Na lista toda, passam no filtro "Top picks" 8 imóveis (antes, 5);
193 deixam de ter número porque a referência era fraca ou contradizia a avaliação.

## O que continua fora

- **Vista e frente**: frente para o mar e fundos no mesmo prédio recebem o mesmo m². O ITBI não diz a posição.
- Andar, estado de conservação, vagas.
- O teste das 949 avaliações da Caixa foi feito uma vez, fora do `market_backtest`; `--listings` repete só a
  comparação simples entre modelo e avaliação.
- O valor é o **declarado** no ITBI, que pode ser menor que o pago.
- Fora da capital não há vendas registradas para testar: a confiança lá nunca é alta.

## Repetir

```
uv run --with openpyxl --with numpy --with pdfplumber python -m screener.market_backtest data/cache/market/ITBI_*.xlsx [--listings leiloes.json]
```

Cerca de um minuto. A comparação com avaliações sai com `--listings`.
