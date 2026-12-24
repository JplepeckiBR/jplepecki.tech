# Como a estimativa de retorno é calculada

É uma **conta de triagem**: ajuda a escolher quais imóveis vale a pena estudar. Não é avaliação, não é laudo e
não substitui a leitura do edital e da matrícula. Código: `src/lib/leiloes/estimate.ts`. A conta roda no
navegador, e todos os números em "Premissas" podem ser mudados.

## A conta, em cinco passos

1. **Valor de mercado** = preço por m² de referência (da rua, do bairro ou da cidade; ver [market.md](market.md)) × área × parte à venda.
   Se o preço por m² vem de anúncios, tiramos antes o desconto de negociação. Se vem de vendas registradas
   (ITBI), não. De onde vem o preço: [market.md](market.md).
   **A conta nunca usa mais que 1,2 vez a avaliação** ([por quê](#o-teto-pela-avaliação)).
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

Sem área, preço ou preço de referência, **não há estimativa**. Nada é chutado.

## Premissas

| Premissa | Padrão | Por quê |
|---|---|---|
| Desconto sobre preço de anúncio | 10% | A pesquisa Raio-X FipeZAP do 3º trimestre de 2026, [noticiada aqui](https://guaiba.com.br/compradores-de-imoveis-e-intencao-de-compra-tem-queda-no-3o-trimestre-aponta-indicador/), indica desconto médio de 9% no Brasil |
| Comissão do leiloeiro | 5% | Vale a do edital. 5% é o usual, inclusive nos leilões e na [Licitação Aberta da Caixa](https://venda-imoveis.caixa.gov.br/editais/EA00750325CPVERE.PDF). Na [Venda Online e Compra Direta da Caixa](https://venda-imoveis.caixa.gov.br/editais/regras-VOL/comocomprar.pdf?v=01) não há comissão. Para venda direta de outros vendedores também consideramos zero: confira o edital |
| ITBI | do município | Tabela abaixo |
| Registro e cartório | 1% do lance | Aproximação. A tabela real é por faixas |
| Dívidas não informadas | reserva de 5% do lance mínimo atual | Metade para IPTU, metade para condomínio. Se o anúncio traz o valor, usamos o valor |
| Reforma | R$ 1.200 por m² | Escolha nossa, para uma reforma simples: cerca de metade do custo de construir novo ([CUB-RJ](https://www.sinduscon-rio.com.br/wp/servicos/custo-unitario-basico/), R$ 2.484/m² em nov/2026). Não há índice oficial de reforma. Terreno não tem reforma |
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

## O teto pela avaliação

A mediana do bairro não vê o prédio. A avaliação (do banco ou do juiz) olhou aquele imóvel. Nos cerca de 4.260
imóveis com avaliação e preço de referência (dezembro/2026), a relação "valor pela mediana ÷ avaliação" tinha
metade dos casos até 1,01, três quartos até 1,22 e 90% até 1,43. Ou seja: em média as duas concordam, e quando a
mediana fica muito acima, o mais provável é que aquele imóvel valha menos que o típico do bairro.

Por isso o valor usado é o **menor** entre o valor pela mediana e **1,2 × a avaliação**, e a tela diz quando isso
acontece. É uma escolha cautelosa: se a avaliação for antiga ou baixa demais, a estimativa vai subestimar.

## Confiança

- **Baixa**, se qualquer um destes:
  - posse, direitos ou só uma fração do imóvel;
  - valor pela mediana acima de 1,6 vez a avaliação, ou abaixo de um terço dela;
  - 10 ou mais imóveis à venda no mesmo número da mesma rua (conjunto em liquidação: a mediana não o representa);
  - área menor que a metade ou maior que o dobro da típica da amostra;
  - terreno avaliado pela mediana da cidade inteira;
  - sem avaliação **e** sem preço do bairro;
  - menos de 10 comparáveis (não vale para preço de prédio, rua ou faixa de tamanho, publicados a partir de 8);
    sem avaliação e com preço de prédio, rua ou faixa acima de 1,5 vez a mediana do bairro; área privativa não informada em apartamento ou loja; fontes divergem sobre a área;
    retorno acima de 200%.
- **Média**, se qualquer um destes: valor pela mediana entre 1,3 e 1,6 vez a avaliação, ou abaixo de 0,7; sem
  avaliação; de 5 a 9 imóveis no mesmo endereço; de 10 a 29 comparáveis (só no preço do bairro ou da cidade); um prédio com
  mais da metade das vendas do grupo; vendas
  com `(p75 − p25) / mediana` acima de 0,5; preço da cidade inteira; fonte sem
  contagem; casa sem área privativa; terreno ou comercial (os preços variam muito).
- **Alta**: nada disso. Na prática: área privativa conhecida, avaliação compatível e preço de prédio, rua ou faixa
  (8 ou mais vendas) ou de bairro ou cidade com 30 ou mais, sem preços muito espalhados nem um prédio dominante.

A tela mostra os motivos. Confiança alta quer dizer que os dados de entrada são bons, **não** que o negócio é bom.
Os limites (1,2, 1,3, 1,6, metade e dobro da área, 10 unidades) são escolhas nossas, ajustadas nos dados de
dezembro/2026; não são uma norma de avaliação.

## Exemplo

Números inventados para o imóvel, preço de referência real. Apartamento de 70 m² na Tijuca, **ocupado**, em
leilão com lance mínimo de R$ 220.000. O edital diz que o IPTU atrasado não passa para o comprador e não fala do
condomínio. Preço de referência: R$ 6.000/m² (vendas registradas no ITBI, 2.062 comparáveis).

| Linha | Conta | Valor |
|---|---|---|
| Valor de mercado | 6.000 × 70 (sem desconto: é preço de venda) | **R$ 420.000** |
| Lance | | R$ 220.000 |
| Comissão | 5% | R$ 11.000 |
| ITBI | 3% | R$ 6.600 |
| Registro | 1% | R$ 2.200 |
| Dívidas | condomínio não informado: 2,5% do lance mínimo | R$ 5.500 |
| Reforma | 70 × 1.200 | R$ 84.000 |
| IPTU + condomínio | 36 meses × (175 + 840) | R$ 36.540 |
| Corretagem na venda | 6% de 420.000 | R$ 25.200 |
| **Custo total** | | **R$ 391.040** |
| **Lucro** | 420.000 − 391.040 | **R$ 28.960** |

- Retorno: 28.960 ÷ (391.040 − 25.200) = **7,9% em 36 meses** (24 + 12 porque está ocupado), ou 0,21% ao mês.
- Meta: 1,1% + 2 × 0,2 (dois alertas: ocupado e dívida) = **1,5% ao mês**; em 36 meses, 1,015^36 = 1,7091 (quatro casas).
- Retorno contra o risco: 0,21 − 1,5 = **−1,29 ponto ao mês**.

O lance máximo, linha a linha:

| Linha | Conta | Valor |
|---|---|---|
| Venda líquida | 420.000 − 6% | R$ 394.800 |
| Trazida a hoje | 394.800 ÷ 1,7091 | R$ 230.999 |
| Custos fixos | 5.500 + 84.000 + 36.540 | R$ 126.040 |
| Sobra para o lance e as taxas | 230.999 − 126.040 | R$ 104.959 |
| Divisor | 1 + 5% + 3% + 1% | 1,09 |
| **Lance máximo** | 104.959 ÷ 1,09 | **R$ 96.293** |

Ao lance mínimo de R$ 220.000 (folga de −R$ 123.707), este imóvel não compensa, apesar de o preço parecer pouco
mais da metade do mercado.

## Buscas que usam a conta

- **Alto padrão Rio** (a busca padrão): apartamentos e casas em 15 bairros, dos mais caros para os mais baratos.
- **Top picks**: o lance mínimo cabe no lance máximo, confiança média ou alta, ordenados pelo retorno contra o risco.
- **Flip rápido**: margem de 30% ou mais para o valor de mercado ((valor − lance mínimo) ÷ valor), retorno
  estimado sem prejuízo, sem os ocupados, sem dívida declarada para o comprador nem alerta no anúncio, venda de banco
  ou extrajudicial. Quem não informa ocupação ou dívidas entra e precisa ser conferido.

Para o número da tela poder ser refeito na calculadora, o fator é arredondado em quatro casas e os valores em
reais inteiros antes de cada passo.

A reforma pesa muito: com as premissas padrão, poucos imóveis passam. Em bairros baratos, R$ 1.200 por m² é uma
parte grande do valor do imóvel; quem vai reformar menos deve mudar a premissa.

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
- O preço de referência não distingue vista, andar ou conservação (nem rua, quando é o do bairro). Prédios populares costumam valer menos que a
  mediana mesmo depois do teto.
- Leilão pode ser anulado ou suspenso.
