# Valor de mercado, configurações e redesenho: andamento

> **Próximo passo (24/12/2026):** PR #51 (branch `leiloes/redesign-city`: o chip de bairro só vale na própria cidade) falta
> revisão independente; depois, merge com `build` e `test` verdes, conferir no ar (Alto padrão: 73 → 72 com os dados das
> 06:59 UTC) e avisar a sessão do vídeo. Em seguida: conferir a página depois da atualização conjunta (alertas, fases, fotos) e
> refazer as imagens de "Como funciona" (`node scripts/leiloes-docs-shots.mjs`).

**Próximo passo:** depois da próxima atualização dos dados, conferir no ar os valores de mercado novos.

| Etapa | Situação |
|---|---|
| Valor de mercado: diagnóstico, modelo, teste, confiança pelo erro | no ar no código (PR #30); os números novos chegam com a próxima atualização ([market-value.md](market-value.md)) |
| Redesenho: Hoje, Explorar, Resumo, Ajustes, tela do imóvel | no ar (PR #32) |
| Configurações dentro de Ajustes | no ar (PR #32) |
| Campos novos de `market` em data-contract.md | descritos, com o `mudancas.json` |

## As telas

| Endereço | Tela |
|---|---|
| `/tools/leiloes/` | Hoje: quantos cabem no lance máximo, três números, os 3 melhores, próximo leilão, dica para a primeira visita |
| `?tela=explorar`, ou qualquer busca (`?p=alto`, `?b=Leblon`) | Explorar: busca, busca pronta, ordem, filtros, lista |
| `?tela=resumo` | Resumo do dia e de 7 dias, com o texto pronto para mandar |
| `?tela=ajustes` | Configurações, idioma, como funciona, legenda, glossário, fontes |
| `#id`, em qualquer uma | Tela do imóvel. Voltar devolve a mesma posição da lista |

## Decisões

- **Um veredito por imóvel** (`src/lib/leiloes/verdict.ts`): verde com folga, amarelo até 10% acima, vermelho acima,
  cinza sem estimativa. Com confiança baixa a folga aparece como "incerto", nunca verde.
- **"Cabe se vazio"** (decisão de produto, JP pode mudar): quase nenhum anúncio diz se há alguém morando, e um imóvel ocupado
  vale bem menos para quem compra. Se a ocupação não é informada e o mínimo só cabe com o imóvel vazio, o sinal é meia
  bolinha âmbar, não verde; a tela do imóvel mostra o máximo se estiver ocupado, e Hoje e Resumo dizem quantos dependem
  disso. Verde fica para o que cabe dos dois jeitos ou é declarado vazio. A conta é a mesma, refeita com `ocupado`.
- **"Folga curta"** e **"Confira antes de dar lance"** (decisão de produto, JP pode mudar): uma leitura dos editais completos dos
  9 imóveis que cabiam em 24/12/2026 não confirmou nenhum: 3 errados e 6 duvidosos (ocupação, recursos, parte ideal,
  cláusulas, avaliação que muda). Por isso: folga menor que o erro comum do valor (`valuation.err`) não é verde; todo imóvel
  que cabe traz a lista do que conferir; e Hoje diz que é só a primeira conta. O título pedido no plano ficou como estava.
- **Hoje e Resumo seguem um perfil de busca**: por padrão, lance mínimo de R$ 4 a 15 milhões, nos 15 bairros de alto padrão,
  apartamentos, casas e terrenos. A faixa muda em Ajustes e fica no aparelho. Entre os que cabem, com confiança média ou alta,
  vêm primeiro os desocupados, depois os que não dizem, depois os ocupados. Se nenhum cabe, a tela diz isso e mostra os mais
  perto de caber, só entre os que têm estimativa, e quantos ficaram sem. O que cabe no estado todo vira só um link. A busca "Melhores negócios" continua no estado todo.
- "Top picks" virou "Melhores negócios" e "Flip rápido", "Revenda rápida". Os endereços (`?p=top`, `?p=flip`) não mudaram.
- A ordem padrão é "Melhores primeiro", nunca o maior preço.
- O preço da lista e a data ao lado são da mesma rodada. A tela do imóvel mostra também a outra data e o preço dela.
- Venda direta em fases (Comprei) não é leilão: só vale o preço da fase de agora. A lista e o sinal usam esse preço; a tela do
  imóvel diz quando cai, para quanto, e se caberia na fase seguinte. Um imóvel que só cabe na fase seguinte não conta como
  "cabe hoje". Dados: `rounds[].date` é o fim da fase, `rounds[].start` a abertura, se publicada.
- Campo vazio não aparece. Exceção: dívida que o anúncio não informa, porque muda o risco.
- Um imóvel com alerta diz isso em vermelho na própria linha da lista ("atenção: …"): os dois piores e quantos mais há.
  Estimativa fraca sozinha é comum (4 em cada 10 imóveis), então aparece em cinza, sem "atenção".
- Tudo no Resumo é do perfil. Nada conta como
  novo antes de 24/12/2026, o dia seguinte ao começo dos dados.

## Conferir

```
npm run test:leiloes && npm run build && node scripts/leiloes-check.mjs
node scripts/leiloes-docs-shots.mjs   # refaz as imagens de "Como funciona"; depois, build de novo
```
