# Auditoria / Audit

[Português](#português) · [English](#english)

## Português

Esta auditoria olha a ferramenta como faria um comprador desconfiado. Dezembro de 2026.

### Em resumo

*Contagens dos dados de 24/12/2026, 11:59 UTC, salvo indicação.*

- **Serve para achar e descartar imóveis. Não serve, sozinha, para decidir um lance.**
- **Nenhum dos 9 imóveis que passavam na conta às 04:50 UTC resistiu à leitura dos documentos.** 3 estavam errados e 6 eram duvidosos (seção 2).
- **É mais fraca justo nos imóveis caros.** Dos 177 imóveis a partir de R$ 1 milhão, só 13 têm estimativa de confiança média ou alta, e 108 não têm estimativa nenhuma.
- **Quase nada passa na conta.** Com as premissas padrão, 6 de 1.893 estimativas de confiança média ou alta têm lance mínimo dentro do lance máximo. Todas as 6 dependem de o imóvel estar vazio. Quatro delas estão entre os 9 já lidos, uma foi lida à parte e sugere morador, e uma ainda não foi lida.
- **Os anúncios de leiloeiros têm erros, e não dá para provar que as correções baixaram a taxa geral.** Em 80 imóveis novos, 2,8% dos valores estavam errados, contra 3,2% antes. Lance mínimo: 2 de 73. Datas e rodadas: 3 de 66. Confira os dois na página do leiloeiro.
- **A ocupação é desconhecida em 93% dos imóveis** e pesa muito no resultado.

### 1. Falhas e erros

| Falha | Como foi achada | Situação |
|---|---|---|
| Imóvel em dois sites misturava preço e datas de dois leilões, uma vez de processos diferentes | Conferência de 151 anúncios com a página de origem | corrigido |
| Fases de proposta (Rymer) viravam rodadas erradas; uma 2ª rodada que não existe (Grupo Lance) | Mesma conferência | corrigido |
| Área do terreno, de servidão ou de parte alugada publicada como área do imóvel | Mesma conferência | corrigido em parte: a última conferência achou mais 3 áreas erradas |
| Matrícula "47069-A" virava "47069", que é outro registro | Mesma conferência | corrigido; nos dados das 15:08 UTC, também nos 2 imóveis do Franco Leilões |
| "28/12/2026" mostrado como data da venda em 112 de 121 imóveis do Leiloeiro Público; é só uma referência | Conferência dos sites novos | corrigido; 3 imóveis ainda trazem essa data, por conferir |
| As dívidas do D1Lance nunca eram lidas; em outro site, o sentido de uma dívida de condomínio saía invertido | Conferência dos sites novos | corrigido |
| A segunda data dos leilões do Sold sumia | Conferência dos sites novos | corrigido |
| O valor sugerido aparece como mínimo quando o site aceita menos (D1Lance) | Última conferência, 80 imóveis | corrigido em 15 imóveis, nos dados das 15:08 UTC |
| Avaliação de uma unidade usada para um lote de várias | Conferência de 151 anúncios | corrigido |
| Logotipo ou capa no lugar da foto | Conferência de 151 anúncios | corrigido em parte: 9 fotos conhecidas ainda erradas |
| Avaliações escritas no edital e não lidas (18 só no Rio Leilões) | Busca nos anúncios sem avaliação | corrigido |
| Dados de um edital com várias unidades se perdiam | Revisor independente | corrigido |
| 29 imóveis do Itaú com o vendedor errado | Revisor independente | corrigido |
| Um lançamento ditava o preço da rua inteira | Conferência manual da Prudente de Morais | corrigido |
| O preço do próprio prédio era ignorado quando baixo; a regra previa 2,18 vezes o valor pago | Revisor independente e teste com vendas reais | corrigido |
| Duas unidades do mesmo prédio poderiam ser juntadas pela correção de repetidos; não aconteceu nos dados | Revisor independente, com casos inventados | corrigido |
| Uma correção nossa trocou um mínimo certo de R$ 450 mil por R$ 300 mil; barrada antes de ir ao ar | Revisor independente, na página oficial | corrigido |
| Cartório de Minas Gerais numa casa da Barra; o erro está na página de origem | Conferência manual | corrigido |
| Fatos já conhecidos sumiam quando faltava tempo para reler documentos (27 valores) | Comparação antes e depois da atualização | corrigido |
| Ao juntar repetidos, o favorito e o link da cópia removida deixam de funcionar (até 12 imóveis) | Revisor independente | aberto |
| Venda direta em duas fases mostrava o preço menor antes da hora, ou só um dos dois | Leitura dos 9 imóveis do perfil e revisor independente | corrigido |
| O valor mínimo final de uma venda aparecia como preço de hoje (R$ 337,5 mil no lugar de R$ 450 mil) | Revisor independente, depois de termos publicado | corrigido |
| "Residem no local" e "alugado" não contavam como ocupado | Leitura de um edital | corrigido |
| Um apartamento de São Conrado aparecia na Gávea por causa do nome da rua | Mesma leitura | corrigido |
| Penhora de uma parte e venda de uma parte eram confundidas | Revisor independente | corrigido |
| O filtro de bairro ignorava a cidade: um "Flamengo" de Maricá contava como Rio | Revisão das telas | corrigido |
| A atualização diária de 24/12 não rodou: o GitHub pula horários | Registro da atualização | corrigido: em 25/12, às 15:57 UTC, a atualização completa rodou sozinha pela primeira vez. A hora varia |
| Nove sites recusam os servidores do GitHub. Seus imóveis somem depois de 14 dias | Registro da atualização | aberto |
| A Caixa também recusa o GitHub: a lista dela na página é a de 22/12, e são 5.029 dos 5.693 imóveis | Registro da atualização de 25/12 | aberto: a página mostra a data da lista, mas imóveis já vendidos podem continuar nela |
| 69 imóveis da Caixa perderam a data e o preço do 2º leilão quando o site do leiloeiro não respondeu | Comparação dos dados de 24 e 25/12 | corrigido no programa; aparece na próxima atualização |
| Um imóvel que parece repetido (Av. Rio Branco 142, mesmo preço até os centavos) e 3 pares com a mesma matrícula, por conferir | Busca por endereço, preço e matrícula iguais | aberto |

**Não testado:** celular de verdade, toque longo nos ícones, pedido de matrícula depois do login e leitura de tela para cegos.

### 2. Imprecisões medidas

**Como:** 191 imóveis abertos, coletados em 24/12/2026, 02:09 UTC, antes das correções acima. São 151 de 31 leiloeiros e 40 da Caixa.
Os juízes foram modelos de IA, com citação da página para cada valor certo de leiloeiro (menos fotos). Nenhuma pessoa revisou o resultado.

| Campo (leiloeiros) | Errado | Está na página e falta aqui |
|---|---|---|
| Lance mínimo | 5 de 119 (4%) | 0 de 119 |
| Datas e rodadas | 13 de 105 (12%) | 11 de 116 (9%) |
| Avaliação | 5 de 94 (5%) | 1 de 95 (1%) |
| Tipo do imóvel | 6 de 148 (4%) | 0 de 148 |
| Área privativa | 0 de 34 | 6 de 40 (15%) |
| Área total | 9 de 94 (10%) | 1 de 95 (1%) |
| Ocupação | 0 de 50 | 4 de 54 (7%) |
| Quem paga as dívidas | 1 de 50 (2%) | 26 de 76 (34%) |
| Judicial ou extrajudicial | 1 de 135 (1%) | 1 de 136 (1%) |
| Matrícula | 2 de 126 (2%) | 7 de 133 (5%) |
| Cartório | 0 de 105 | 17 de 122 (14%) |
| Fotos | 12 de 122 (10%) | 0 de 122 |
| **Todos os campos** | **57 de 1.782 (3,2%)** | **80 de 1.862 (4,3%)** |

- **Piores fontes** (erros e faltas somados): Rymer, Portal Zuk e De Paula (14%), Rafael Coutinho (13%). São de 36 a 78 valores por fonte.
- **Por fonte e campo** há no máximo 6 imóveis: serve para achar defeito, não para dar taxa. A tabela completa está em [accuracy.md](accuracy.md).
- **Caixa:** nenhum erro ao copiar a lista. Isso não testa se a lista da Caixa está certa: as páginas dela pedem CAPTCHA e não são lidas.
- **230 valores não puderam ser conferidos** e não contam como certos.

**Depois das correções:** 80 imóveis de leiloeiros sorteados entre os que ninguém tinha conferido, com os dados de 24/12/2026, 11:59 UTC.

| | Antes (151 imóveis) | Depois (80 imóveis) |
|---|---|---|
| Valores errados | 57 de 1.782 (3,2%) | 28 de 1.013 (2,8%) |
| Está na página e falta aqui | 80 de 1.862 (4,3%) | 49 de 1.062 (4,6%) |
| Lance mínimo errado | 5 de 119 (4%) | 2 de 73 (3%) |
| Datas e rodadas erradas | 13 de 105 (12%) | 3 de 66 (5%) |
| Fotos erradas | 12 de 122 (10%) | 7 de 55 (13%) |

- **A diferença está dentro do acaso.** As correções resolveram os casos achados, mas imóveis novos trazem problemas novos. Não dá para dizer que os dados melhoraram no geral.
- **Lance mínimo:** nos 2 erros, ambos do D1Lance, mostramos o valor sugerido, e o site aceita menos (por exemplo, R$ 20 mil em vez de R$ 16 mil).
- **A própria conferência errou.** A primeira contagem dava 34 erros. Outro revisor reabriu as páginas de 3 imóveis e viu que 6 valores estavam certos: em 2 deles, o valor menor era um número interno do site; no outro, era de outro lote. Só os erros contestados passaram por essa terceira leitura, então a taxa pode estar um pouco otimista.
- **Faltam avisos:** 2 imóveis invadidos apareciam sem alerta. Ao todo faltaram 10 avisos jurídicos, e metade só estava no edital.
- **Dívidas:** a informação faltava em 15 casos, 11 deles só no edital.
- **Conferência dupla:** um segundo leitor de IA, sem ver o primeiro veredito, concordou com 152 de 152 valores certos e 26 de 32 errados. O que faltava não foi conferido duas vezes.
- **Vistas aéreas:** das 16 publicadas, 13 estavam certas, 2 erradas e 1 ficou em dúvida.

**Sites novos**, medidos à parte: 34 imóveis de 6 sites, coletados em 24/12/2026, 03:31 UTC. Errados: 22 de 438 valores (5%). Faltando: 19 de 457 (4%).
- **Datas:** 16 de 32 erradas. Em 9 delas, a ferramenta mostrava "28/12/2026" como data da venda, mas o site diz que é só uma referência, que vai mudando.
- **Dívidas:** faltavam em 8 de 20. Em um caso o sentido estava invertido: o anúncio diz que a dívida não sai do preço.
- **LeilãoVip (43 imóveis) não foi medido:** o site pediu menos acessos.

**Os imóveis que passam na conta**, lidos um a um, com todos os documentos que abriram (dados de 24/12/2026, 04:50 UTC). O da Caixa não teve o edital lido, porque o site pede CAPTCHA:

| Quantos | O que o edital ou a matrícula diz |
|---|---|
| 2 | Alguém mora ou morava no imóvel. Ocupado, o lance máximo cai e a conta não fecha |
| 1 | A avaliação será atualizada no dia do leilão, então o mínimo não é final |
| 1 | Há recursos pendentes |
| 1 | Cláusula de inalienabilidade ainda na matrícula |
| 1 | Só um terço do imóvel foi penhorado |
| 1 | Outra pessoa alega ter a posse |
| 2 | Ocupação sem confirmação |

Todos os 9 deixam de passar se estiverem ocupados. Em 5, a folga é menor que 3%, bem abaixo do erro da própria estimativa.
**Passar na conta é um convite para ler o edital, não um sinal para dar lance.** A leitura foi feita por IA e não é parecer jurídico.

**Os 9 imóveis do perfil do comprador** (casas, apartamentos e terrenos nos bairros nobres do Rio, lance mínimo de R$ 4 a 15 milhões), lidos em 24/12/2026 com os documentos que abriram; vários editais não estavam disponíveis. Os 4 que têm lance máximo calculado não cabem nele. Os outros 5 não têm estimativa. Todos tinham algo errado, faltando ou impossível de confirmar:

- 3 são vendas diretas da Fazenda Nacional (Comprei), mostradas com datas que não são de leilão.
- 1 página se contradiz: R$ 11 milhões no alto e "lance mínimo" de R$ 4,5 milhões no texto.
- 1 já teve leilão marcado por outra vara, com resultado desconhecido.
- 1 anúncio não abre mais (erro 404), e era o mais perto de caber.
- 1 da Caixa pede R$ 4,9 milhões, com avaliação da própria Caixa de R$ 2,8 milhões. O dado está certo: o preço é que é alto.
- 1 mostrava o número de outro processo (já corrigido), e 1 pode ter mínimo de R$ 10 milhões, não 11,5.

**Preço de mercado**, com o método novo, testado em 11.521 vendas de agosto a outubro de 2026 no Rio que ele não tinha visto:

| Caso | Erro típico (mediana) | Com o método antigo |
|---|---|---|
| Todas as vendas | 14,0% | 15,9% |
| Prédio com menos de 5 vendas | 17,9% | 20,2% |
| Prédio sem nenhuma venda anterior | 22,3% | 23,8% |
| 15 bairros nobres, prédio sem venda anterior | 17,1% | 20,8% (medido só em 8 bairros) |
| Casas | 24,9% | 29,8% |

Metade das estimativas erra mais que isso. O detalhe por bairro está em [market-value.md](market-value.md).

**Onde a estimativa é mais fraca:** casas (a Barra erra 27%, com 82 vendas testadas; Joá, Itanhangá e Lagoa têm vendas de menos para medir); apartamentos grandes nas ruas mais caras (26% a 37%); terrenos (37%); fora da capital, onde o preço vem de anúncios e não há vendas para testar.
São justamente os imóveis que o comprador procura.
A reforma (R$ 1.200/m²) é um chute nosso e muda tudo: com R$ 800, "Melhores negócios" vai de 6 para 18; com R$ 600, para 35. Se o mercado estiver 20% abaixo do estimado, sobram no máximo 2. **Atualização de 24/12, à noite:** o comprador informou R$ 1.000, 2.000 e 3.000; o padrão agora é R$ 2.000, e com ele só 1 imóvel passa.

### 3. O que falta, por valor para o comprador

1. **Alertas jurídicos mais completos.** Desde 24/12 a ferramenta avisa de recursos, cláusulas, posse disputada, penhora parcial e avaliação que vai mudar, mas só quando consegue ler o documento e em frases que conhece.
2. **Ocupação confiável**, com o custo de desocupar. Hoje só contamos o tempo (12 meses).
3. **Aviso automático de imóvel novo ou de preço que caiu.** Os concorrentes que olhamos na seção 6 têm. O Resumo já traz o texto, mas ninguém recebe.
4. **Mais imóveis no alvo.** Entre R$ 4 e 15 milhões, há só 8 casas, apartamentos ou terrenos na Barra, Leblon e Ipanema.
5. **As vendas usadas como comparação**, uma por uma, para o comprador julgar.
6. **Andamento do processo judicial**, com recursos que podem anular o leilão.
7. **Resultado dos leilões passados:** por quanto vendeu, ou se ninguém comprou.
8. **Mapa.** As coordenadas já são calculadas; falta a tela.
9. **Financiamento na conta.** Hoje a conta supõe pagamento à vista.
10. **Anotações e favoritos em mais de um aparelho.** Hoje ficam só no navegador.

### 4. O que confunde ou sobra

O redesenho de 24/12/2026 já resolveu várias queixas: um veredito por imóvel, as duas datas com os dois preços, nomes em português, filtros num só lugar e folga pequena em amarelo. Continua:

- **"Cabem no seu lance máximo" promete demais**, pelo que mostra a seção 2. A página já avisa logo abaixo que é só a primeira conta, mas o título continua. Dizer "passam na primeira conta".
- **Hoje e Resumo já seguem o perfil do comprador** (faixa de preço, bairros e tipos). Mas o filtro "Alto padrão" do Explorar ainda é só por bairro e traz apartamentos de R$ 325 mil.
- **"Mais perto de caber" pode destacar imóveis ruins.** Em 24/12, os três primeiros eram um com o anúncio fora do ar, um com penhora sobre só 63,7% e um com preços que se contradizem.
- **"Revenda rápida" traz 382 imóveis**, quase todos acima do lance máximo. Com a reforma padrão de R$ 2.000 (24/12, à noite), são 11.
- **Hoje e Resumo repetem** os mesmos melhores imóveis. Dá para juntar.
- **Muitas premissas em Ajustes.** Reforma, prazo e meta mudam o resultado; as outras podiam ficar num "avançado".

### 5. Ideias novas, por valor contra esforço

| # | Ideia | Valor | Esforço |
|---|---|---|---|
| 1 | "Por que não": o preço em que cada imóvel passaria a valer a pena | alto | baixo |
| 2 | Lista de conferência antes do lance, por tipo de leilão, para imprimir | alto | baixo |
| 3 | Resumo semanal por e-mail: novos, preço menor, leilão em 7 dias | alto | médio |
| 4 | Faixa em vez de número único: lance máximo pessimista, provável e otimista | alto | baixo |
| 5 | Marcar imóveis que voltaram a leilão e quanto o mínimo caiu | alto | médio |
| 6 | Mostrar as vendas do prédio e da rua que formam o preço | alto | médio |
| 7 | Custo de desocupar, com advogado, acordo e meses sem renda | alto | médio |
| 8 | Aviso "dado não conferido" com link para o trecho do edital | médio | médio |
| 9 | Comparar até três imóveis lado a lado | médio | baixo |
| 10 | Botão "achei um erro neste imóvel" | médio | baixo |
| 11 | Agenda: pôr as duas datas no calendário do celular | médio | baixo |
| 12 | Conferência automática de 30 anúncios por semana, com a taxa de erro na página | médio | médio |
| 13 | Histórico de arremates para ajustar o preço de mercado | alto | alto |

### 6. Como ganhar dinheiro

Nenhuma destas opções foi testada. Receitas são estimativas nossas.
**Tamanho do mercado:** as contagens variam muito. O [Mapa do Leilão](https://mapadoleilao.com.br/radar) contou 52.624 lotes no RJ em 12 meses, com veículos e vendas diretas. O [Leilão Imóvel](https://blog.leilaoimovel.com.br/mercado-de-leiloes-de-imoveis-dados-2026/) contou 28.759 leilões de imóveis de janeiro a novembro de 2026; o site recusou nossa segunda conferência.
Só cerca de 12% dos leilões e vendas online encerrados da Caixa terminam em venda, no país todo, desde 2012 ([Martelo Batido](https://martelobatido.com.br/leilao-caixa)). Aplicando isso ao número menor, seriam uns 3.500 imóveis vendidos por ano no RJ. É um chute de ordem de grandeza: mistura bases diferentes, e um comprador pode levar vários.

| Opção | Cliente | Preço | Tamanho | Maior risco | Teste de uma semana |
|---|---|---|---|---|---|
| **A. Dossiê de um imóvel** (a melhor para começar) | Quem vai dar o primeiro lance | R$ 99 a 249. Há relatório automático por [R$ 29,90](https://martelobatido.com.br/planos) e assessoria humana, da busca ao lance, por [R$ 7 mil mais 5%](https://www.mestredosleiloes.com/assessoria/). Não achamos preço público para algo no meio | 100 a 300 por ano, a R$ 150 em média: R$ 15 a 45 mil | Responder por uma dívida não vista; dar parecer jurídico sem advogado | Oferecer em 20 imóveis e vender 3, feitos à mão |
| **B. Avisos pagos** | Investidor que compra sempre | R$ 29,90 por mês. O [Leiloário](https://leiloario.com.br/planos) cobra de R$ 7,89 a 57,88 por semana; o [Lance Rápido](https://www.lancerapido.com.br/) vende avisos por R$ 9,90 a 59,90 por mês | 50 a 200 assinantes a R$ 29,90: R$ 18 a 72 mil por ano | Concorrentes nacionais com mais recursos, a partir de R$ 9,90 por mês | Formulário com o preço à vista. Meta: 50 inscritos e 5 pagando adiantado |
| **C. Parceria com imobiliária credenciada na Caixa** | A imobiliária, que recebe comissão da Caixa | De 40% a 50% da comissão. Ela seria de uns R$ 7 mil: 5% ([apresentação da Caixa, 2023](https://creci-pb.gov.br/wp-content/uploads/2023/03/Edital_Credenciamento.pdf), taxa atual não confirmada) de um [preço médio nacional de R$ 141 mil](https://blog.hubinvestimoveis.com.br/balanco-o-que-mudou-no-estoque-de-imoveis-da-caixa/) | 12 vendas por ano: R$ 34 a 42 mil. É otimista: em 2023, 53% das imobiliárias credenciadas não tinham vendido nada | Receber comissão sem CRECI | Falar com 3 imobiliárias e contar cliques em "quero ajuda com este imóvel" |
| **D. Versão com a marca de outra empresa** | Imobiliária ou escritório pequeno | R$ 200 a 500 por mês | 5 clientes a R$ 300: R$ 18 mil por ano | Suporte e licença dos dados | Mostrar um modelo a 10 empresas |

**Descartado:** receber parte de honorários de advogado (o [Estatuto da OAB, art. 34](https://www.planalto.gov.br/ccivil_03/leis/l8906.htm), proíbe) e vender a base de dados ou contatos de devedores.

#### Riscos legais e das fontes

Não é parecer jurídico. **Cobrar muda a situação:** a leitura destes sites foi pensada para uso pessoal.

- **Caixa:** diz que as informações do site são dela ([termos](https://www.caixa.gov.br/termos-de-uso/Paginas/default.aspx)) e responde a robôs com CAPTCHA, um teste para provar que é uma pessoa. A ferramenta não resolve o CAPTCHA, mas ainda pede a lista uma vez por dia. São 89% dos imóveis, e em 24/12 a lista publicada era a do dia 22, porque o site recusou a mais nova. Pedir autorização antes de cobrar.
- **Leiloeiros:** lemos os termos de poucos. Alguns sites barram robôs de IA; a ferramenta os lê porque não é um deles e não esconde quem é. Para uso comercial, perguntar a cada um.
- **Fotos** pertencem aos sites. A ferramenta mostra a foto a partir do site de origem e não a copia. Não sabemos se isso basta.
- **Preços de A Corrida dos Bairros:** licença CC BY 4.0, mas os [termos](https://acorridadosbairros.com.br/termos/) pedem consulta para uso comercial em volume.
- **ITBI:** a página da Prefeitura não diz qual é a licença.
- **LGPD:** nomes não são publicados, mas endereço com "ocupado" pode identificar uma família. Falta um canal para pedir a retirada.
- **Corretagem e avaliação:** são atividades reguladas. A estimativa nunca deve ser chamada de laudo.

**Perguntas para um advogado antes do primeiro real:** uso da lista da Caixa; termos dos principais leiloeiros e fotos; divisão de comissão; até onde um alerta é parecer jurídico.

## English

This audit looks at the tool the way a sceptical buyer would. December 2026.

### In short

*Counts are from the data of 24 Dec 2026, 11:59 UTC, unless stated otherwise.*

- **It is good for finding and ruling out properties. On its own, it is not good enough to decide a bid.**
- **None of the 9 listings that passed the sum at 04:50 UTC survived a reading of the documents.** 3 were wrong and 6 doubtful (section 2).
- **It is weakest exactly where prices are high.** Of the 177 listings at R$1 million or more, only 13 have a medium- or high-confidence estimate, and 108 have no estimate at all.
- **Almost nothing passes the sum.** With the default assumptions, 6 of 1,893 medium- or high-confidence estimates have a minimum bid within the maximum bid. All 6 depend on the property being vacant. Four of them are among the 9 already read, one was read separately and suggests a resident, and one has not been read yet.
- **Auctioneer listings contain errors, and we cannot prove that the fixes lowered the overall rate.** In 80 new listings, 2.8% of values were wrong, against 3.2% before. Minimum bid: 2 of 73. Dates and rounds: 3 of 66. Check both on the auctioneer's page.
- **Occupancy is unknown for 93% of listings**, and it changes the result a lot.

### 1. Flaws and bugs

| Flaw | How it was found | Status |
|---|---|---|
| A property on two sites mixed the price and dates of two auctions, once from different court cases | Comparing 151 listings with their source pages | fixed |
| Proposal phases (Rymer) became wrong rounds; a second round that does not exist (Grupo Lance) | Same check | fixed |
| Area of the land, an easement or a leased part published as the property's area | Same check | partly fixed: the last check found 3 more wrong areas |
| Matrícula "47069-A" became "47069", which is a different record | Same check | fixed; in the data of 15:08 UTC, also on the 2 Franco Leilões listings |
| "28/12/2026" shown as the sale date on 112 of 121 Leiloeiro Público listings; it is only a reference | Check of the new sites | fixed; 3 listings still carry that date, to be checked |
| D1Lance's debts were never read; on another site, the meaning of a condo debt came out reversed | Check of the new sites | fixed |
| The second date of Sold's auctions was dropped | Check of the new sites | fixed |
| The suggested value is shown as the minimum when the site accepts less (D1Lance) | Last check, 80 listings | fixed on 15 listings, in the data of 15:08 UTC |
| One unit's appraisal used for a lot of several units | Check of 151 listings | fixed |
| Logo or cover art in place of the photo | Check of 151 listings | partly fixed: 9 known photos still wrong |
| Appraisals written in the notice but not read (18 at Rio Leilões alone) | Searching listings without an appraisal | fixed |
| Facts lost from notices covering several units | Independent reviewer | fixed |
| 29 Itaú properties with the wrong seller type | Independent reviewer | fixed |
| One new development set the price for its whole street | Manual check of Prudente de Morais | fixed |
| A building's own low price was ignored; the rule predicted 2.18 times what was paid | Independent reviewer, then a test on real sales | fixed |
| Two units in one building could be merged by the fix for repeats; it did not happen in the data | Independent reviewer, with made-up cases | fixed |
| One of our fixes changed a correct minimum of R$450,000 to R$300,000; stopped before going live | Independent reviewer, on the official page | fixed |
| A registry office in Minas Gerais for a house in Barra; the error is on the source page | Manual check | fixed |
| Known facts vanished when there was no time to re-read documents (27 values) | Comparing the data before and after a refresh | fixed |
| When repeats are merged, a favourite or link to the removed copy stops working (up to 12 listings) | Independent reviewer | open |
| Direct sales in two phases showed the lower price too early, or only one of the two | Reading the 9 profile listings, and an independent reviewer | fixed |
| The lowest price a sale can reach was shown as today's (R$337,500 instead of R$450,000) | Independent reviewer, after we had published it | fixed |
| "Residem no local" (people live there) and "alugado" (rented) did not count as occupied | Reading one notice | fixed |
| A São Conrado flat was filed under Gávea because of its street's name | Same reading | fixed |
| Seizing a share and selling a share were confused | Independent reviewer | fixed |
| The neighbourhood filter ignored the city: a "Flamengo" in Maricá counted as Rio | Review of the screens | fixed |
| The daily refresh of 24 Dec never ran: GitHub skips scheduled times | Refresh log | fixed: on 25 Dec, at 15:57 UTC, the full refresh ran by itself for the first time. The hour varies |
| Nine sites refuse GitHub's servers. Their listings vanish after 14 days | Refresh log | open |
| Caixa refuses GitHub too: its list on the page is that of 22 Dec, and it makes up 5,029 of the 5,693 listings | Refresh log of 25 Dec | open: the page shows the list's date, but sold properties may still be on it |
| 69 Caixa listings lost their date and second-round price when the auctioneer's site did not answer | Comparing the data of 24 and 25 Dec | fixed in the program; shows from the next refresh |
| One property that looks repeated (Av. Rio Branco 142, same price to the cent) and 3 pairs with the same matrícula, still to be checked | Searching for equal address, price and matrícula | open |

**Not tested:** a real phone, long-press on the icons, a matrícula order after login, and screen readers.

### 2. Measured inaccuracies

**How:** 191 open listings, collected on 24 Dec 2026 at 02:09 UTC, before the fixes above. 151 came from 31 auctioneers and 40 from Caixa.
The judges were AI models, with a quote from the page for every correct auctioneer value except photos. No person reviewed the result.

| Field (auctioneers) | Wrong | On the page but missing here |
|---|---|---|
| Minimum bid | 5 of 119 (4%) | 0 of 119 |
| Dates and rounds | 13 of 105 (12%) | 11 of 116 (9%) |
| Appraisal | 5 of 94 (5%) | 1 of 95 (1%) |
| Property type | 6 of 148 (4%) | 0 of 148 |
| Private area | 0 of 34 | 6 of 40 (15%) |
| Total area | 9 of 94 (10%) | 1 of 95 (1%) |
| Occupancy | 0 of 50 | 4 of 54 (7%) |
| Who pays the debts | 1 of 50 (2%) | 26 of 76 (34%) |
| Court or out-of-court | 1 of 135 (1%) | 1 of 136 (1%) |
| Matrícula | 2 of 126 (2%) | 7 of 133 (5%) |
| Registry office | 0 of 105 | 17 of 122 (14%) |
| Photos | 12 of 122 (10%) | 0 of 122 |
| **All fields** | **57 of 1,782 (3.2%)** | **80 of 1,862 (4.3%)** |

- **Worst sources** (wrong and missing together): Rymer, Portal Zuk and De Paula (14%), Rafael Coutinho (13%). That is 36 to 78 values per source.
- **Per source and field** there are at most 6 listings: enough to find defects, not to quote a rate. Full table in [accuracy.md](accuracy.md).
- **Caixa:** no errors copying its list. That does not test whether the list itself is right: its pages ask for a CAPTCHA and are not read.
- **230 values could not be checked** and are not counted as correct.

**After the fixes:** 80 auctioneer listings drawn at random from those nobody had checked, on the data of 24 Dec 2026, 11:59 UTC.

| | Before (151 listings) | After (80 listings) |
|---|---|---|
| Wrong values | 57 of 1,782 (3.2%) | 28 of 1,013 (2.8%) |
| On the page but missing here | 80 of 1,862 (4.3%) | 49 of 1,062 (4.6%) |
| Wrong minimum bid | 5 of 119 (4%) | 2 of 73 (3%) |
| Wrong dates or rounds | 13 of 105 (12%) | 3 of 66 (5%) |
| Wrong photos | 12 of 122 (10%) | 7 of 55 (13%) |

- **The difference is within chance.** The fixes solved the cases we found, but new listings bring new problems. We cannot say the data got better overall.
- **Minimum bid:** in both errors, at D1Lance, we showed the suggested value, and the site accepts less (for example R$20,000 instead of R$16,000).
- **The check itself made mistakes.** The first count gave 34 errors. Another reviewer reopened the pages of 3 listings and found 6 values were right: in 2 of them the lower figure was internal to the site; in the other it belonged to a different lot. Only disputed errors got this third reading, so the rate may be slightly optimistic.
- **Missing warnings:** 2 invaded properties had no alert. In all, 10 legal warnings were missing, half of them stated only in the notice.
- **Debts:** the information was missing in 15 cases, 11 of them stated only in the notice.
- **Double check:** a second AI reader who did not see the first verdict agreed with 152 of 152 right values and 26 of 32 wrong ones. Missing values were not checked twice.
- **Aerial views:** of the 16 published, 13 were right, 2 wrong and 1 could not be settled.

**New sites**, measured separately: 34 listings from 6 sites, collected on 24 Dec 2026 at 03:31 UTC. Wrong: 22 of 438 values (5%). Missing: 19 of 457 (4%).
- **Dates:** 16 of 32 wrong. In 9 of them the tool showed "28/12/2026" as the sale date, but the site says it is only a reference, and it keeps moving.
- **Debts:** missing in 8 of 20. In one case the meaning was reversed: the ad says the debt does not come out of the price.
- **LeilãoVip (43 listings) was not measured:** the site asked for fewer requests.

**The listings that pass the sum**, read one by one, with every document that would open (data of 24 Dec 2026, 04:50 UTC). The Caixa listing's notice was not read, because the site asks for a CAPTCHA:

| How many | What the notice or registry says |
|---|---|
| 2 | Someone lives or lived there. If occupied, the maximum bid drops and the sum fails |
| 1 | The appraisal will be updated on the auction day, so the minimum is not final |
| 1 | Appeals are pending |
| 1 | A clause against selling is still on the registry |
| 1 | Only a third of the property was seized |
| 1 | Someone else claims possession |
| 2 | Occupancy could not be confirmed |

All 9 stop passing if occupied. In 5 the margin is under 3%, well below the error of the estimate itself.
**Passing the sum is a reason to read the notice, not a signal to bid.** The reading was done by AI and is not legal advice.

**The 9 properties in the buyer's range** (homes and land in Rio's prime neighbourhoods, minimum bid of R$4 to 15 million), read on 24 Dec 2026 with the documents that would open; several notices were not available. The 4 with a calculated maximum bid do not fit it. The other 5 have no estimate. All had something wrong, missing or impossible to confirm:

- 3 are direct sales by the federal treasury (Comprei), shown with dates that are not auction days.
- 1 page contradicts itself: R$11 million at the top and a "minimum bid" of R$4.5 million in the text.
- 1 had already been set for auction by another court, with an unknown result.
- 1 ad no longer opens (error 404), and it was the closest to fitting.
- 1 from Caixa asks R$4.9 million against Caixa's own appraisal of R$2.8 million. The data is right; the price is high.
- 1 showed another case's number (now fixed), and 1 may have a minimum of R$10 million, not 11.5.

**Market price**, with the new method, tested on 11,521 sales from August to October 2026 in Rio that it had not seen:

| Case | Typical error (median) | With the old method |
|---|---|---|
| All sales | 14.0% | 15.9% |
| Building with fewer than 5 sales | 17.9% | 20.2% |
| Building with no earlier sale | 22.3% | 23.8% |
| 15 prime neighbourhoods, building with no earlier sale | 17.1% | 20.8% (measured on only 8 neighbourhoods) |
| Houses | 24.9% | 29.8% |

Half of the estimates are off by more than this. Details by neighbourhood are in [market-value.md](market-value.md).

**Where the estimate is weakest:** houses (Barra is off by 27%, on 82 tested sales; Joá, Itanhangá and Lagoa have too few sales to measure); large flats on the most expensive streets (26% to 37%); land (37%); outside the capital, where prices come from adverts and there are no sales to test against.
These are exactly the properties the buyer is looking for.
Renovation (R$1,200/m²) is our own guess and changes everything: at R$800, "Melhores negócios" (best deals) goes from 6 to 18; at R$600, to 35. If the market is 20% below the estimate, at most 2 remain. **Update, 24 Dec, evening:** the buyer gave R$1,000, 2,000 and 3,000; the default is now R$2,000, and with it only 1 property passes.

### 3. What is missing, by value to a buyer

1. **More complete legal warnings.** Since 24 Dec the tool warns of appeals, clauses, disputed possession, partial seizure and an appraisal that will change, but only when it can read the document and only for wording it knows.
2. **Reliable occupancy**, with the cost of eviction. Today only the time is counted (12 months).
3. **Automatic alerts for new listings and price drops.** The alert services listed in section 6 have them. The Resumo screen writes the text, but nobody receives it.
4. **More properties in the target range.** Between R$4 and 15 million there are only 8 homes or plots in Barra, Leblon and Ipanema.
5. **The comparable sales themselves**, one by one, so the buyer can judge.
6. **Progress of the court case**, including appeals that could void the auction.
7. **Results of past auctions:** the sale price, or that nobody bought.
8. **A map.** Coordinates are now worked out; the screen is missing.
9. **Financing in the sum.** Today it assumes cash.
10. **Notes and favourites on more than one device.** Today they stay in the browser.

### 4. What confuses or could go

The redesign of 24 Dec 2026 already solved several complaints: one verdict per listing, both dates with both prices, names in Portuguese, filters in one place and small margins in amber. Still open:

- **"Fit your maximum bid" promises too much**, given section 2. The page now warns right below that it is only a first calculation, but the headline stays. Say "pass a first calculation".
- **Hoje and Resumo now follow the buyer's profile** (price range, neighbourhoods and types). But the "Alto padrão" filter in Explorar still goes by neighbourhood only and includes flats at R$325,000.
- **"Mais perto de caber" (closest to fitting) can highlight poor properties.** On 24 Dec the first three were one whose ad is offline, one with only 63.7% of it seized and one with contradictory prices.
- **"Revenda rápida" returns 382 listings**, nearly all above the maximum bid. With the R$2,000 renovation default (24 Dec, evening), 11.
- **Hoje and Resumo repeat** the same best listings. They could be merged.
- **Too many assumptions in Ajustes.** Renovation, months and goal change the result; the rest could sit under "advanced".

### 5. New ideas, by value against effort

| # | Idea | Value | Effort |
|---|---|---|---|
| 1 | "Why not": the price at which each property would become worth it | high | low |
| 2 | A printable checklist before bidding, by type of auction | high | low |
| 3 | Weekly e-mail: new, cheaper, auction within 7 days | high | medium |
| 4 | A range instead of one number: pessimistic, likely and optimistic maximum bid | high | low |
| 5 | Mark properties that came back to auction and how far the minimum fell | high | medium |
| 6 | Show the building and street sales behind the price | high | medium |
| 7 | Cost of eviction, with lawyer, settlement and months without income | high | medium |
| 8 | An "unverified" mark linking to the passage in the notice | medium | medium |
| 9 | Compare up to three properties side by side | medium | low |
| 10 | A "this listing is wrong" button | medium | low |
| 11 | Add both auction dates to the phone's calendar | medium | low |
| 12 | An automatic check of 30 listings a week, with the error rate on the page | medium | medium |
| 13 | A record of winning bids to correct the market price | high | high |

### 6. Ways to make money

None of these has been tested. Revenue figures are our own estimates.
**Market size:** counts vary a lot. [Mapa do Leilão](https://mapadoleilao.com.br/radar) counted 52,624 lots in the state in 12 months, including vehicles and direct sales. [Leilão Imóvel](https://blog.leilaoimovel.com.br/mercado-de-leiloes-de-imoveis-dados-2026/) counted 28,759 property auctions from January to November 2026; the site refused our second check.
Only about 12% of Caixa's closed auctions and online sales end in a sale, nationwide, since 2012 ([Martelo Batido](https://martelobatido.com.br/leilao-caixa)). Applied to the smaller number, that suggests some 3,500 properties sold a year in the state. It is an order-of-magnitude guess: it mixes different sources, and one buyer may take several.

| Option | Customer | Price | Size | Main risk | One-week test |
|---|---|---|---|---|---|
| **A. A dossier on one property** (best to start with) | Someone about to make a first bid | R$99 to 249. Automatic reports sell for [R$29.90](https://martelobatido.com.br/planos), human advice, from search to bid, for [R$7,000 plus 5%](https://www.mestredosleiloes.com/assessoria/). We found no public price for anything in between | 100 to 300 a year at R$150 on average: R$15,000 to 45,000 | Liability for a missed debt; giving legal advice without a lawyer | Offer it on 20 listings and sell 3, made by hand |
| **B. Paid alerts** | An investor who buys regularly | R$29.90 a month. [Leiloário](https://leiloario.com.br/planos) charges R$7.89 to 57.88 a week; [Lance Rápido](https://www.lancerapido.com.br/) sells alerts for R$9.90 to 59.90 a month | 50 to 200 subscribers at R$29.90: R$18,000 to 72,000 a year | National rivals with more features, from R$9.90 a month | A sign-up form that shows the price. Goal: 50 sign-ups, 5 paying in advance |
| **C. Partnership with a Caixa-accredited estate agency** | The agency, which Caixa pays a commission | 40% to 50% of the commission. That would be about R$7,000: 5% ([Caixa presentation, 2023](https://creci-pb.gov.br/wp-content/uploads/2023/03/Edital_Credenciamento.pdf), current rate not confirmed) of a [national average price of R$141,000](https://blog.hubinvestimoveis.com.br/balanco-o-que-mudou-no-estoque-de-imoveis-da-caixa/) | 12 sales a year: R$34,000 to 42,000. That is optimistic: in 2023, 53% of accredited agencies had sold nothing | Receiving commission without a broker's licence (CRECI) | Talk to 3 agencies and count clicks on "help me with this property" |
| **D. A version under another firm's brand** | A small agency or law firm | R$200 to 500 a month | 5 clients at R$300: R$18,000 a year | Support work and data licences | Show a mock-up to 10 firms |

**Ruled out:** taking a share of a lawyer's fees (banned by [the Bar statute, art. 34](https://www.planalto.gov.br/ccivil_03/leis/l8906.htm)) and selling the database or debtors' contacts.

#### Legal and source risks

This is not legal advice. **Charging changes the situation:** these sites are read on the basis of personal use.

- **Caixa** says the information on its site belongs to it ([terms](https://www.caixa.gov.br/termos-de-uso/Paginas/default.aspx)) and answers robots with a CAPTCHA. The tool does not solve the CAPTCHA, but it still requests the list once a day. It is 89% of the listings, and on 24 Dec the published list was from the 22nd, because the site refused the newer one. Ask for permission before charging.
- **Auctioneers:** we read the terms of only a few. Some sites bar AI crawlers; the tool reads them because it is not one and says who it is. For commercial use, ask each one.
- **Photos** belong to the sites. The tool displays each photo from its source and does not copy it. We do not know whether that is enough.
- **A Corrida dos Bairros prices:** the licence (CC BY 4.0) allows use with credit, but the [terms](https://acorridadosbairros.com.br/termos/) ask for contact before commercial use in volume.
- **ITBI sales data:** the city's page does not state a licence.
- **Privacy law (LGPD):** names are not published, but an address marked "occupied" can identify a family. There is no channel to request removal.
- **Brokerage and appraisal** are regulated activities. The estimate must never be called an appraisal report.

**Questions for a lawyer before the first real:** use of Caixa's list; terms of the main auctioneers and photos; commission sharing; when a warning becomes legal advice.
