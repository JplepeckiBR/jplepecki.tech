# Como a estimativa de retorno é calculada

É uma **conta de triagem**: ajuda a escolher quais imóveis vale a pena estudar. Não é avaliação, não é laudo e
não substitui a leitura do edital e da matrícula. Código: `src/lib/leiloes/estimate.ts`. A conta roda no
navegador, e todos os números em "Ajustes" podem ser mudados.

## A conta, em cinco passos

1. **Valor de mercado** = preço por m² de referência (da rua, do bairro ou da cidade; ver [market.md](market.md)) × área × parte à venda.
   Se o preço por m² vem de anúncios, tiramos antes o desconto de negociação. Se vem de vendas registradas
   (ITBI), não. Se há avaliação, o valor fica entre as duas ([como](#a-avaliação-entra-na-conta)).
2. **Custos**: lance, comissão do leiloeiro, ITBI, registro, dívidas que ficam com o comprador, reforma, IPTU e
   condomínio enquanto o imóvel está com você, e corretagem na venda.
3. **Retorno no período** = lucro ÷ dinheiro investido. Lucro é o valor de mercado menos todos os custos. O
   dinheiro investido é tudo, menos a corretagem (que sai do valor da própria venda). Mostramos também o
   equivalente por mês.
4. **Meta** (o mínimo para valer a pena): uma taxa ao mês `h` = 1,1% **mais 0,2 ponto para cada alerta**, composta
   pelos `X` meses. `X` são os meses até vender, mais os meses para desocupar se o imóvel está ocupado.
5. **Lance máximo**:

   ```
   lance máximo = (venda líquida ÷ (1 + h)^X − custos fixos) ÷ (1 + comissão + ITBI + registro)
   ```

   - **venda líquida** = valor de mercado × (1 − corretagem);
   - **custos fixos** = dívidas que ficam com o comprador + reforma + IPTU e condomínio por `X` meses.

   Nesse lance, venda líquida ÷ total investido = (1 + h)^X. Se a conta dá negativo, o lance máximo é zero.
   A **folga** é o lance máximo menos o lance mínimo.

A reserva para dívidas não informadas é uma porcentagem do **lance mínimo atual**, um valor fixo, e não do lance
que se está calculando. Assim a conta pode ser refeita à mão.

O lance máximo parte do valor de mercado: **se a confiança nesse valor é baixa, a do lance máximo também é**.

**Retorno contra o risco** = retorno ao mês − `h`. É o que sobra acima do exigido para aquele imóvel, já contados os
alertas. A ordem “Retorno vs. risco” usa este número.

Sem área, preço ou preço de referência, **não há estimativa**. Também não há quando a referência erra demais nos testes
(mais de 35% na metade dos casos) ou quando vendas e avaliação diferem mais de 2,2 vezes. Nada é chutado.

## Premissas

| Premissa | Padrão | Por quê |
|---|---|---|
| Desconto sobre preço de anúncio | 10% | A pesquisa Raio-X FipeZAP do 3º trimestre de 2026, [noticiada aqui](https://guaiba.com.br/compradores-de-imoveis-e-intencao-de-compra-tem-queda-no-3o-trimestre-aponta-indicador/), indica desconto médio de 9% no Brasil |
| Comissão do leiloeiro | 5% | Vale a do edital. 5% é o usual, inclusive nos leilões e na [Licitação Aberta da Caixa](https://venda-imoveis.caixa.gov.br/editais/EA00750325CPVERE.PDF). Na [Venda Online e Compra Direta da Caixa](https://venda-imoveis.caixa.gov.br/editais/regras-VOL/comocomprar.pdf?v=01) não há comissão. Para venda direta de outros vendedores também consideramos zero: confira o edital |
| ITBI | do município | Tabela abaixo |
| Registro e cartório | 1% do lance | Aproximação. A tabela real é por faixas |
| Dívidas não informadas | reserva de 5% do lance mínimo atual | Metade para IPTU, metade para condomínio. Se o anúncio traz o valor, usamos o valor |
| Reforma | R$ 2.000 por m² ("média") | Informada em 24/12/2026 por quem compra e reforma: simples R$ 1.000, média R$ 2.000, completa e mobiliada R$ 3.000 (com armários embutidos, sofás, TVs, geladeira e eletrodomésticos, como para Airbnb). Para comparar, construir novo custa R$ 2.484/m² pelo [CUB-RJ](https://www.sinduscon-rio.com.br/wp/servicos/custo-unitario-basico/) (nov/2026). Não há índice oficial de reforma. Terreno não tem reforma |
| IPTU | 0,5% do valor de mercado por ano | Aproximação |
| Condomínio | R$ 12 por m² por mês | Aproximação. Não entra em casa fora de condomínio nem em terreno |
| Corretagem na venda | 6% | O [CRECI-RJ cita de 5% a 6%](https://creci-rj.gov.br/corretor-de-imoveis-62-anos-de-bons-servicos-e-realizacao-de-sonhos/) |
| Prazo até vender | 24 meses (de 6 a 60) | Comprar, regularizar, reformar e vender costuma levar mais do que se planeja. Fora do intervalo, vale o limite |
| Meses a mais se ocupado | 12 | Tempo para desocupar. Pode ser bem mais |
| Meta mensal | 1,1% | Referência de uma aplicação sem risco |
| Acréscimo por alerta | 0,2 ponto ao mês | Margem para o que pode dar errado. Somado à meta mensal, pesa mais quanto maior o prazo |

### ITBI por município

Conferido em fonte oficial em dezembro/2026 (os links estão em `src/lib/leiloes/taxes.json`):

| Município | Alíquota |
|---|---|
| Rio de Janeiro, Nova Iguaçu, Belford Roxo, Mesquita | 3% |
| Itaboraí | 2,5% |
| Niterói, São Gonçalo, Duque de Caxias, Campos dos Goytacazes, Itaguaí, Magé, Maricá | 2% |
| Demais municípios | 3% (**suposição**, não conferida) |

## Alertas

Cada um soma 0,2 ponto à meta mensal:

- ocupação não informada
- imóvel ocupado
- IPTU ou condomínio por conta do comprador, ou não informado
- ação judicial sobre o imóvel
- só uma fração do imóvel à venda
- só posse ou direitos, sem a propriedade
- fontes divergem sobre a área
- fontes divergem sobre o preço

## A avaliação entra na conta

O preço por m² vem de vendas parecidas. A avaliação (do banco ou do juiz) olhou aquele imóvel. O valor de mercado é a média
geométrica das duas: `vendas^(1 − p) × avaliação^p`, com `p` = 0,5, ou 0,3 quando há vendas do próprio prédio. Sem
avaliação, valem só as vendas. O teste que levou a esses pesos está em [market-value.md](market-value.md).

## Confiança

É o **erro medido**, não uma opinião: cada preço de referência traz o quanto estimativas iguais erraram em vendas reais.

| Rótulo | Erro mediano |
|---|---|
| Alta | até 13% |
| Média | 14% a 22% |
| Baixa | 23% a 35% |
| Sem estimativa | acima de 35% |

- Avaliação a até 42% das vendas: o erro cai (×0,86), menos quando o preço já é do prédio, em que isso não foi testado.
- Avaliação mais longe: o erro sobe para pelo menos 26%, ou 30%.
- A faixa provável mostrada na tela usa o erro que 4 em cada 5 estimativas não passam.

Alguns casos o teste não enxerga, e só podem baixar o rótulo:

- **para baixa**: posse, direitos ou fração; fontes que divergem sobre a área; retorno acima de 200%; área 4 vezes maior
  ou menor que a típica do bairro; 10 ou mais imóveis à venda no mesmo endereço, sem preço do prédio;
- **no máximo média**: de 5 a 9 imóveis no mesmo endereço (ou mais, com preço do prédio); área privativa não informada fora da capital.

A tela mostra os motivos. Confiança alta quer dizer que o valor de mercado costuma acertar, **não** que o negócio é bom.

## Exemplo

Números inventados para o imóvel, preço de referência real. Apartamento de 70 m² na Tijuca, **ocupado**, em
leilão com lance mínimo de R$ 220.000. O edital diz que o IPTU atrasado não passa para o comprador e não fala do
condomínio, e o anúncio não traz avaliação. Preço de referência: R$ 6.000/m² (vendas registradas no ITBI, 2.062 comparáveis).

| Linha | Conta | Valor |
|---|---|---|
| Valor de mercado | 6.000 × 70 (sem desconto: é preço de venda) | **R$ 420.000** |
| Lance | | R$ 220.000 |
| Comissão | 5% | R$ 11.000 |
| ITBI | 3% | R$ 6.600 |
| Registro | 1% | R$ 2.200 |
| Dívidas | condomínio não informado: 2,5% do lance mínimo | R$ 5.500 |
| Reforma | 70 × 2.000 | R$ 140.000 |
| IPTU + condomínio | 36 meses × (175 + 840) | R$ 36.540 |
| Corretagem na venda | 6% de 420.000 | R$ 25.200 |
| **Custo total** | | **R$ 447.040** |
| **Prejuízo** | 420.000 − 447.040 | **−R$ 27.040** |

- Retorno: −27.040 ÷ (447.040 − 25.200) = **−6,4% em 36 meses** (24 + 12 porque está ocupado), ou −0,18% ao mês.
- Meta: 1,1% + 2 × 0,2 (dois alertas: ocupado e dívida) = **1,5% ao mês**; em 36 meses, 1,015^36 = 1,7091 (quatro casas).
- Retorno contra o risco: −0,18 − 1,5 = **−1,68 ponto ao mês**.

O lance máximo, linha a linha:

| Linha | Conta | Valor |
|---|---|---|
| Venda líquida | 420.000 − 6% | R$ 394.800 |
| Trazida a hoje | 394.800 ÷ 1,7091 | R$ 230.999 |
| Custos fixos | 5.500 + 140.000 + 36.540 | R$ 182.040 |
| Sobra para o lance e as taxas | 230.999 − 182.040 | R$ 48.959 |
| Divisor | 1 + 5% + 3% + 1% | 1,09 |
| **Lance máximo** | 48.959 ÷ 1,09 | **R$ 44.917** |

Ao lance mínimo de R$ 220.000 (folga de −R$ 175.083), este imóvel não compensa, apesar de o preço parecer pouco
mais da metade do mercado.

## Buscas que usam a conta

- **Alto padrão Rio** (a busca padrão): apartamentos e casas em 15 bairros, dos mais caros para os mais baratos.
- **Top picks**: o lance mínimo cabe no lance máximo, confiança média ou alta, ordenados pelo retorno contra o risco.
- **Flip rápido**: margem de 30% ou mais para o valor de mercado ((valor − lance mínimo) ÷ valor), retorno
  estimado sem prejuízo, sem os ocupados, sem dívida declarada para o comprador nem alerta no anúncio, venda de banco
  ou extrajudicial. Quem não informa ocupação ou dívidas entra e precisa ser conferido.

Para o número da tela poder ser refeito na calculadora, o fator é arredondado em quatro casas e os valores em
reais inteiros antes de cada passo.

A reforma pesa muito. O padrão passou de R$ 1.200 para R$ 2.000 por m² em 24/12/2026, com base na resposta de quem compra.
As mesmas buscas, nos mesmos dados (5.646 imóveis abertos, 24/12/2026, 15:08 UTC):

| Reforma por m² | Top picks | Flip rápido | Hoje: cabem no perfil |
|---|---|---|---|
| R$ 1.200 (padrão antigo) | 6 | 382 | 0 de 8 |
| R$ 1.000 (simples) | 10 | 581 | 0 de 8 |
| **R$ 2.000 (média, padrão)** | **1** | **11** | **0 de 8** |
| R$ 3.000 (completa e mobiliada) | 1 | 2 | 0 de 8 |

- No perfil (R$ 4 a 15 milhões, 15 bairros) nada muda na contagem: 5 dos 8 não têm estimativa, e os outros 3 já estavam
  bem acima do lance máximo. O mais perto, na Barra (mínimo de R$ 4,5 mi), foi de R$ 2,51 mi para R$ 2,05 mi.
- A conta usa o mesmo valor de venda em qualquer nível. Uma reforma completa e mobiliada costuma vender ou alugar por
  mais, e isso **não** está na conta: com R$ 3.000 o lance máximo sai baixo demais se a obra valoriza o imóvel.
- Em bairros baratos, R$ 2.000 por m² é uma parte grande do valor do imóvel; quem vai reformar menos deve mudar o número.

## O que a conta não vê

- **Imposto sobre ganho de capital não está descontado.** Pessoa física paga em geral a partir de 15% sobre o lucro
  na venda, com algumas isenções. Consulte um contador.
- **O ITBI pode vir maior.** Calculamos sobre o lance, mas a prefeitura pode cobrar sobre o valor que ela atribui
  ao imóvel. Em Niterói, por exemplo, o município entende que
  [leilão extrajudicial não é arrematação judicial](https://www.fazenda.niteroi.rj.gov.br/site/acordao-2703-2021/).
- Laudêmio e foro (imóveis em terreno de marinha, comuns na orla).
- Juros de financiamento, advogado para desocupação, taxas extras de condomínio.
- Aluguel recebido no período.
- Estado real do imóvel: não há visita.
- O preço de referência não distingue vista, andar ou conservação.
- Leilão pode ser anulado ou suspenso.
