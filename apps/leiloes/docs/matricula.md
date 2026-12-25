# A matrícula: grátis primeiro, cartório depois

**Ordem na tela do imóvel** (24/12/2026):

1. **Cópia grátis.** Se quem vende publica a matrícula, o botão vira "Ver matrícula" e abre o arquivo deles, com a data de
   emissão quando conseguimos ler e um aviso se ela tem mais de 30 dias. Se a cópia está dentro do edital, o link abre
   na página certa.
2. **O que o edital cita.** Número, cartório e ônus ("R-5 hipoteca"), sem dizer que ainda valem.
3. **Sem cópia,** "Pedir matrícula" abre o portal oficial com o número e o cartório já copiados.

Nunca republicamos a cópia: ela traz nome e CPF de donos e devedores. Só saem daqui o link, a página, a data e o tipo
de cada ônus. Não há WhatsApp, pagamento nem senha de cartório em nenhum passo.

## Quantos têm cópia grátis

Antes: dados de 24/12/2026, 15:08 UTC (5.646 imóveis abertos). Depois: primeira atualização com este código, 25/12/2026, 17:32 UTC (5.693).

| | Com cópia grátis antes | Com a cópia da Caixa |
|---|---|---|
| Todos | 500 (9%) | 5.364 (94%) |
| Só leiloeiros (sem os que só a Caixa anuncia) | 500 de 916 (55%) | 634 de 963 (66%) |
| **Perfil do comprador** | **4 de 8** | **5 de 8** |

A Caixa publica a cópia de cada imóvel
num endereço com o número dele. A lista dela não traz esse link; montamos a partir do número. Conferência: os 118 links
que leiloeiros já davam seguem essa forma, e em 36 imóveis sorteados as 36 cópias abriram e são do imóvel anunciado (pela rua
ou pela área exata). O programa só lê as cópias da Caixa nos 15 bairros de `documents.PRIORITY` (Barra e arredores, orla da Zona Sul, Tijuca, Icaraí); nas outras, o
botão abre a cópia e a página diz que não lemos a data. Em 25/12 a Caixa recusou os servidores do GitHub (38 cópias), então a
atualização diária também não lê as desses bairros; o link continua na página.

Dos 8 imóveis do perfil, os 3 sem cópia: dois têm número e cartório, então o portal abre com eles copiados; o terceiro
(Ipanema, Rafael Coutinho) não diz o número na página, e o site não deixa programas lerem os documentos.

## Os caminhos pagos, comparados

Pesquisa de 24/12/2026, só em páginas públicas, sem login nem pedido. "Visto" está na página; o resto está marcado.

| Caminho | Link já preenchido? | Pedido por API? | Preço no Rio | Observação |
|---|---|---|---|---|
| [RI Digital](https://ridigital.org.br/VisualizarMatricula/DefaultVM.aspx?from=menu) (ONR, oficial) | Não | Só com convênio (abaixo) | R$ 52,18 ver; R$ 193,54 certidão | **É o que usamos** |
| [Site do Registro de Imóveis](https://www.registrodeimoveis.org.br/servicos/certidao) | Não | Não | igual | Leva ao RI Digital |
| Sites dos ofícios do Rio ([1º](https://www.1sri-rj.com.br/), [2º](https://cartorio.2rgi-rj.com.br/), [6º](https://6ri-rj.com.br/), [7º](https://www.7ri-rj.com.br/), [8º](https://8ri-rj.com.br/), [10º](https://10ri-rj.com.br/), [11º](https://www.11rirj.com.br/)) | Não | Não | igual | Encaminham ao portal do ONR |
| [Infosimples](https://infosimples.com/consultas/registradores-matric-pedido/) | Não se aplica | Sim | taxa da consulta **mais** o preço oficial | Pede a senha do portal ou um certificado digital |
| [Cartório Fácil](https://cartoriofacil.com/product/matricula-atualizada-do-imovel?attribute_pa_uf-matricula=rio-de-janeiro) | Só o estado | Não vista | R$ 69,90 ver; R$ 259,90 certidão | Privado, cerca de 34% mais caro; CNPJ não encontrado |
| [E-Cartório](https://e-cartoriodobrasil.com/pedido/imoveis/certidao-de-inteiro-teor-do-imovel), [Central das Certidões](https://www.centraldascertidoes.com.br/servicos/registro-de-imoveis/certidao-de-matricula), [Docket](https://docket.com.br/) | Não vista | Não vista | não visto | Empresas privadas |
| [Cartório em Casa](https://www.cartorioemcasa.com.br/) | n/a | n/a | n/a | Só vimos registro civil |

### O que uma integração paga exigiria (não feita)

- **Oficial:** o ONR tem um [Web Service](https://ridigital.org.br/Suporte/frmIntegracaoViaWebService.aspx) com
  [especificação pública](https://ridigital.org.br/downloads/Especificacao_wssaec_dev.pdf), que pede certidão e visualização.
  É para "usuário corporativo" com convênio, pedido por e-mail ao ONR. Os
  [termos](https://ridigital.org.br/Auth/frmTermosAcessoUnico.aspx) citam o Poder Público e o Judiciário; achamos difícil
  uma empresa privada conseguir, mas isso só o ONR responde.
- **Infosimples:** conta própria no portal com créditos, mais a [tabela deles](https://infosimples.com/consultas/precos/)
  (consumo mínimo de R$ 100 por mês; consultas a partir de R$ 0,22).
- **O problema das duas:** alguém teria de pagar por cada usuário, cobrar dele e guardar o documento. Os termos do ONR
  dizem que a senha é "de uso pessoal e intransferível", então usar a do visitante não é opção.

### Regras que valem aqui

- Qualquer pessoa pode pedir certidão sem dizer o motivo ([Lei 6.015, art. 17](https://www.planalto.gov.br/ccivil_03/leis/l6015compilada.htm)),
  mas precisa se identificar ([Provimento CNJ 149/2023, art. 123](https://atos.cnj.jus.br/atos/detalhar/5243)).
- Dado público continua protegido: o uso deve respeitar a finalidade da publicação
  ([LGPD, art. 7º, § 3º](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709.htm)). Por isso só linkamos.
- Isto é leitura nossa, não parecer jurídico.

**Não verificado:** parâmetros de endereço no aplicativo e no mapa do ONR; os sites do 4º, 5º, 9º e 12º ofícios (os endereços
tentados não abriram); se a Infosimples atende os cartórios do RJ; os termos de revenda dos intermediários.

# Como pedir no portal

Conferido em **23/12/2026**, no RI Digital (o portal nacional dos Registros de Imóveis, do ONR).
O endereço antigo, `registradores.onr.org.br`, redireciona para `ridigital.org.br`.

## Antes de começar

Você precisa de duas informações: **o cartório** (ofício de Registro de Imóveis) e **o número da matrícula**.

Não sabe o cartório?

- Cidade do Rio: [bairros de cada um dos 12 ofícios](https://www.registrodeimoveis.org.br/paginas-geral-095),
  com mapa da Corregedoria para buscar por endereço. Alguns bairros são divididos entre ofícios: confira pelo endereço.
- Outras cidades: [Mapa do Registro de Imóveis](https://mapa.onr.org.br).

## Passo a passo

1. Abra a [Visualização de Matrícula](https://ridigital.org.br/VisualizarMatricula/DefaultVM.aspx?from=menu)
   (ou a [Certidão Digital](https://ridigital.org.br/CertidaoDigital/frmPedidosCertidao.aspx?from=menu&digital=1)).
2. Entre com e-mail e senha, certificado digital, certificado em nuvem, Gov.br, IdRC ou e-Not.
   Para ativar um cadastro novo, o manual pede certificado digital, Gov.br ou IdRC.
3. Escolha o estado, leia e aceite as condições, escolha a cidade e o cartório.
4. Digite o número da matrícula. Na certidão, escolha **Matrícula - Inteiro Teor**, pedida por **Matrícula**.
5. Pague e acompanhe o pedido no próprio portal.

O portal **não preenche nada pelo link**. Ao abrir por aqui, o número e o cartório já vão copiados.

Em Niterói e Nova Iguaçu, cada cartório aparece como uma "cidade" separada na lista (por exemplo,
"NITERÓI - 9º REGISTRO DE IMÓVEIS DA 3º CIRCUNSCRIÇÃO").

## Visualização ou certidão?

| | Visualização | Certidão digital (inteiro teor) |
|---|---|---|
| O que é | Imagem da matrícula | Documento assinado pelo cartório |
| Vale como certidão? | **Não.** Serve só para consulta | Sim |
| Preço na cidade do Rio | **R$ 52,18** | **R$ 193,54** |
| Preço nas outras cidades conferidas | R$ 51,06 a R$ 52,10 | R$ 189,41 a R$ 193,20 |
| Prazo | Na hora | 4 horas úteis; 5 dias úteis se a matrícula for manuscrita ou transcrição |
| Validade | Fica aberta por 24 horas (pode salvar em PDF) | 30 dias para atos notariais; download por 120 dias |

- A visualização custa cerca de **27%** da certidão. A suposição antiga de R$ 20 a 30 estava errada.
- A visualização pode não mostrar os registros e averbações dos **últimos 3 dias úteis**, não certifica ônus
  nem prenotações em andamento. **Antes de dar o lance, confira a situação atual com a certidão.**
- A certidão de inteiro teor do RJ certifica os ônus que constam do imóvel (Código de Normas, art. 1.055).
  Alguns cartórios também listam "Ônus Reais" como tipo separado; na maioria dos conferidos, está inativo.
- Os valores mudam: o RJ corrige os emolumentos em **1º de janeiro**. Os daqui são de 2026;
  confira em [Valores dos serviços](https://ridigital.org.br/ConsultaTaxas/frmConsultaTaxas.aspx) (sem login).

## Pagamento

Pix, boleto (com taxa; até 3 dias úteis para compensar), cartão de crédito (com acréscimo de juros) ou saldo em
créditos. O manual da certidão descreve essas formas. O manual da visualização (2024) diz que é preciso ter
**créditos no sistema**; os créditos são comprados por Pix, boleto ou cartão.

## Cartórios no portal

Todos os abaixo aparecem em [Informações dos cartórios](https://ridigital.org.br/CartorioNacional/CartorioNacional.aspx),
a lista oficial com o CNS, e todos deram preço de visualização na consulta de valores.

| Cidade | Cartório: CNS |
|---|---|
| Rio de Janeiro | 1º: 09.234-6 · 2º: 08.891-4 · 3º: 08.915-1 · 4º: 09.334-4 · 5º: 08.927-6 · 6º: 09.361-7 · 7º: 09.338-5 · 8º: 08.972-2 · 9º: 08.942-5 · 10º: 08.854-2 · 11º: 08.858-3 · 12º: 15.777-6 |
| Niterói | 2º (1ª circ.): 08.905-2 · 2º (2ª circ., antigo 6º): 16.312-1 · 4º: 16.313-9 · 7º: 08.971-4 · 9º: 08.941-7 · 14º: 09.010-0 · 15º: 09.210-6 · 16º: 08.866-6 |
| Duque de Caxias | 1º: 08.871-6 · 3º: 09.064-7 · 6º: 08.931-8 · 7º: 08.935-9 |
| Nova Iguaçu | 2º: 08.898-9 · 4º: 09.235-3 · 5º: 08.969-8 · 6º: 08.929-2 · 8º: 08.938-3 |
| São Gonçalo | 2º: 09.339-3 · 3º: 08.964-9 · 4º: 09.340-1 · 6º: 09.077-9 |

## Fontes

- [Valores dos serviços, RI Digital](https://ridigital.org.br/ConsultaTaxas/frmConsultaTaxas.aspx): preços e prazos.
- [Portaria CGJ-RJ nº 516/2026](https://www.tjrj.jus.br/documents/d/cgj/portaria_n_516-26_cgj): tabelas de
  emolumentos desde 09/03/2026. Certidão do imóvel: tabela 05.4, item 6 (R$ 124,08 antes de acréscimos).
  Visualização: tabela 05.4, item 13 "b", que remete ao item 2 da tabela 01 (R$ 34,52 antes de acréscimos).
- [Código de Normas CGJ-RJ, parte extrajudicial](https://www.tjrj.jus.br/documents/d/cgj/0_codigo_de_normas_extrajudicial_anotado_compilado_atializado_em_12-02-2026_com_sumario): art. 1.055.
- Manuais do RI Digital: [certidão](https://ridigital.org.br/Downloads/SAEC_CertidaoDigital.pdf),
  [visualização](https://ridigital.org.br/Downloads/SAEC_MatriculaOnline.pdf),
  [cadastro](https://ridigital.org.br/Downloads/MANUALSAECCADASTRO.pdf),
  [compra de créditos](https://ridigital.org.br/Downloads/SAEC_CompraCredito.pdf).
- Avisos "Mais informações" das páginas de Visualização e de Certidão: validade, 24 horas e 3 dias úteis.

## O que foi verificado

- As duas páginas de pedido, a de valores e a de cartórios responderam HTTP 200 sem login em 23/12/2026
  (`/CertidaoDigital/Default.aspx` redireciona, 302, para a página de pedido). As de pedido só mostram o formulário
  de entrada: para pedir, é preciso login.
- **Preenchimento pelo link: não suportado.** Com `?matricula=…&cns=…` nada é preenchido na página de entrada;
  o valor só se repete no `action` do formulário. Os scripts públicos abertos (`geral.js`, `JavaScript.js`,
  `JavaScriptForms.js`, `arisp.urlcleaner.js`) não leem parâmetros; o último os apaga da barra de endereço.

## O que não foi verificado

- O que acontece **depois do login**: nenhuma conta foi usada. Não sabemos se o servidor aproveita algum
  parâmetro ali, nem se a visualização aceita Pix direto.
- Se todos os cartórios fora do 1º da capital cobram o mesmo pela certidão: conferimos um por cidade.
- O prazo real de cada cartório; a tabela mostra o prazo anunciado.
- A busca por endereço dentro do mapa do ONR.
