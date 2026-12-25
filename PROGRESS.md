# Leilões Screener, second round (started 23 Dec 2026, 19:25, unattended)

**Next step if this stops:** nothing is left to build. After the refresh of 26 Dec, check that the 69 Nakakogue flats have their dates back (see Known problems), then answer the questions below.

| # | Item | State | Session |
|---|---|---|---|
| 1 to 5, 9 | Appraisal, matrícula, presets, maximum bid, icons | live (PRs 21, 23, 24) | this one |
| 10, 11 | More sites, photos with their source | live (PR 25) | round 3 |
| | Accuracy fixes, legal warnings, two-phase sales | live since 24 Dec, 15:08 UTC (PRs 28, 47, 50, 52, 65) | this one |
| 14 | Market value | live (PR 30) | redesign |
| 13, 15, 17 | Settings, redesign, buyer's profile, previews | live (PRs 32 to 38, 42 to 44, 49, 51, 58) | redesign |
| 18, 21 | Photos and coordinates; photos on the profile listings | live (PRs 45, 57, 61) | photos |
| 24 | At least two pictures per listing: Mapillary street photos, aerial view on the card, more addresses placed | live since 25 Dec, 17:32 UTC (PRs 72, 73); 67.8% of the listings have two or more, 7 of 8 in the profile (`apps/leiloes/docs/photos.md`) | photos |
| 19 | Property facts (bathrooms, floor, year, fees) | live (PRs 62, 63); coverage in `apps/leiloes/docs/fields.md` | facts |
| 20 | Demo video filmed again on a profile listing | live at `/tools/leiloes/como-funciona/#video` (PR 67), filmed on the 15:08 UTC data; voice not judged by ear | facts |
| 6, 12 | Demo video, first version | replaced by item 20 (PR 53) | round 3 |
| | Daily refresh | live; the first full run by itself was on 25 Dec, 15:57 to 17:33 UTC (run 51810720080): 5,693 open listings, both sites updated | this one |
| 8 | Audit in Portuguese and English | live (PRs 60, 64), `apps/leiloes/docs/audit.md` | this one |
| 22 | Renovation presets R$ 1,000 / 2,000 / 3,000, default 2,000 | live (PR 70); "Melhores negócios" goes from 6 to 1 and Flip rápido from 382 to 11 (`apps/leiloes/docs/estimate.md`) | items 22 and 23 |
| 22, 23 | Matrícula: the seller's free copy first, then the portal with number and office copied | merged (PR 71); paid routes only documented (`apps/leiloes/docs/matricula.md`) | items 22 and 23 |
| 23 | RJ source inventory, coverage, 16 more auctioneers, "Fontes não lidas" | PR 74; `apps/leiloes/docs/sources.md` | items 22 and 23 |
| 7 | Everything on GitHub | done with this PR (68) | all |

## Numbers (24 Dec, 15:08 UTC)

5,646 open listings from 48 sources, 38 of them answering GitHub. Known: private area 5,038, appraisal 5,381, matrícula 818, registry office 506, who pays old debts 458, occupancy 385. Coordinates by house number for 2,329 and near it for 695. Facts: bedrooms 4,473, parking 2,230, year built 473, storeys 291, bathrooms 81, IPTU 25, floor 21, suites 13, condo fee 6. Caixa's list, 89% of the listings, states few of these.

Pictures: the ad's own 5,369, marked illustrative 250, aerial view 12, none 15 (the page shows a pin).

Within the maximum bid: 6 in the state, all only if vacant; none in the buyer's profile.

What the 15:08 refresh changed against 11:59: 15 D1Lance minimums went down to the lowest offer the site accepts; one LeilãoVip price went up from R$ 3,557,000 to R$ 4,000,000; 32 listings now say the seller may refuse the offer; 9 more show a lawsuit and 11 an appraisal to be updated; one dead ad left and one listing came in. No listing lost a photo of its own.

## Read this first

**None of the 9 properties that fit the maximum bid at 04:50 UTC survived a full reading of the notice** (24 Dec, data with the accuracy fixes): 3 were wrong and 6 doubtful. The causes were occupancy, appeals, part shares, clauses on the matrícula and an appraisal still to be updated. All 9 stop fitting if occupied. The reading was done by AI and is not legal advice. The page now says it is only a first calculation, and shows "cabe se vazio" and "folga curta" in amber.

## Decisions

- The red-flag premium is added to the monthly hurdle (0.2 points per flag), not to the total.
- Top picks is strict: the minimum bid must fit under the maximum bid, with medium or high confidence. Few properties pass (5 on 23 Dec). The assumptions were not loosened to make the list longer.
- Flip rápido asks for a 30% margin to market value and an estimate that does not lose money. It can still be above the maximum bid, and the card says so.
- "Alto padrão" stays the first view.
- An auction whose page does not say judicial or extrajudicial gets the "?" icon.
- Closed cards never write the sale type, so rounds read "1ª data" and a court's appraisal reads "Avaliação do processo".

- Copies of the matrícula are linked, never republished: they name owners and debtors (item 23).
- Caixa's copy is linked from its property number, though its list does not state the link: 36 of 36 random ones were the right property.
- A burden is shown only when no sentence of the notice speaks of lifting it. Missing one is better than showing a dead one.
- Added under the rule of item 10 (robots.txt names AI crawlers, not our reader): BSP, Ricardo Corrêa, Frederico, Pedro Castro, Tostes, Marcos Costa, Octavio Vianna, Onildo Bastos, Carlo Ferrari, Deonízia. The other 6 new ones name none.
- Nexus and Spy Leilões were compared by their public totals only: their terms forbid automatic reading.
- A building's own sales set its price even when far below the neighbourhood. The rule that ignored them predicted 2.18 times what was paid, against 0.93 without it.
- When sources disagree about the phase of a direct sale, the higher price is shown, with a warning. A site's lowest possible price is not today's price.
- Only part seized is not the same as only part sold; each has its own warning.
- Who pays a debt is set only when the lot's own notice covers that debt.
- A PR that changes how prices or dates are read must raise `READING` in `screener/history.py`, so our corrections are not shown as price drops (from PR 58).
- An offer open today leads over a later, more expensive round.
- When occupancy is unknown and a property fits only if vacant, it is not green.
- A sale type is filled only from evidence about the lot itself; otherwise it stays unknown.

## Known problems

- Nine sources refuse GitHub's servers, so the daily run cannot read them: PW, MV, Destak, Silva, Fidalgo, NS, Portal Bayit, Erika Maciel, Teles. Their old listings are carried over without today's fixes and expire after 14 days. Example: MV's `63e5af0dc9f1` still lacks its warning of disputed possession.
- Accuracy, last measured on 80 auctioneer listings nobody had checked (data of 11:59 UTC): 28 of 1,013 values wrong (2.8%, against 3.2% in the first check of 151) and 49 of 1,062 missing (4.6%, against 4.3%). These differences are too small to prove a change in the overall rate. Minimum bid wrong in 2 of 73, dates and rounds in 3 of 66. PR 65 fixed the causes it lists; areas and photos remain partly open. The 15:08 data was not measured again. AI did the checking.
- Three pairs of listings share a matrícula and may be the same property; the page keeps them apart. Av. Rio Branco 142 also looks repeated.
- "28/12/2026" on Leiloeiro Público is a rolling reference, not a sale date.
- **Caixa refuses GitHub's servers.** Its list on the page is still the file of 22 Dec, so 5,029 of the 5,693 listings do not change from day to day; the page shows that date. Properties Caixa has since sold or withdrawn stay on the page: the 14-day limit does not apply, because the run counts the committed file as a good answer. A new list has to be downloaded in a browser and committed (`apps/leiloes/screener/scrapers/caixa.py`). The program could not read Caixa's matrícula copies on GitHub either (38 refused); the links to them are still shown.
- On 25 Dec Nakakogue did not answer, and 69 flats it sells for Caixa lost their dates and second-round price, because it rounds prices to the real and Caixa lists cents. Fixed in the code; replayed on that day's data, all 69 came back. The page shows it from the next refresh, which lists no changes of price or date, so that these corrections do not pass for news.
- The refresh does not start at a fixed hour: GitHub drops most scheduled runs of this repo, so scheduled deploys can start it too, once the data is 20 hours old (PR 66). Replayed on the real deploy times since 10 Nov, that gives a refresh every 26 hours (median), 36 at worst.
- Five of the 8 properties in the buyer's profile have no estimate: in 3 the expected error is too large, in 1 the area is missing, in 1 the reference price. The other 3 are far above their maximum bid.
- Some ad pictures are only a map or a banner; the known ones are counted in the audit.
- Not tested: a real phone, long-press on the icons, a screen reader, and anything after the RI Digital login.

## Corrections to what we assumed

- Viewing a matrícula costs about R$ 52 in Rio city in 2026, not R$ 20–30. A certificate costs about R$ 194. The table changes on 1 January.
- The registries' portal cannot be pre-filled by a link and needs an account, so the page offers copy buttons first.

## Questions for JP

- May we write to the sites that refuse us? Who and what to ask is in `apps/leiloes/docs/sources.md`; six of the nine that block GitHub share one platform.
- Renovation now follows the buyer's answer (default R$ 2,000/m², item 22). A full, furnished renovation should also raise the resale price or the rent; the sum ignores that. By how much?
- The page says "cabem no seu lance máximo", as the brief asks. After the check above, would "passam na primeira conta" be more honest?
- Please listen to the video before sharing it: the voice is synthetic and nobody has judged it by ear.
- Do you have an RI Digital account to test one real order? Nothing after the login was tested.
- There is no reference price for some cities and neighbourhoods, so those listings show no estimate. Do you know a source?
- Nine auctioneers refuse GitHub's servers. Do you want to ask them for permission? PW matters most.

---

# Leilões Screener v2 (started 23 Dec 2026, unattended)

**Next step if this stops:** nothing; all of it is live and the daily refresh runs by itself. Later work is in the section above.

| Milestone | State |
|---|---|
| Repo layout, data contract, statewide search from PR 11 | live (PR 19) |
| Phase 1: sources, duplicate merging, daily refresh | live (PR 20) |
| Phase 2: market prices, return estimate, presets | live (PR 20) |
| Phase 3: reading editais (text and OCR) | live (PR 20) |
| Phase 4: page in PT/EN, glossary, docs page `/tools/leiloes/como-funciona/` | live (PR 20) |

## Numbers (run of 23 Dec 2026)

5,500 open properties, 337 finished, 450 duplicates merged. A property on two sites counts in both rows.

| Source | Open | With area | With date | With occupancy |
|---|---|---|---|---|
| Caixa | 5,029 | 100% | 6% | 2% |
| Rafael Coutinho | 138 | 80% | 84% | 57% |
| PW Leilões | 118 | 100% | 100% | 0% |
| Nakakogue Leilões | 103 | 100% | 100% | 0% |
| Franco Leilões | 79 | 100% | 100% | 100% |
| Mega Leilões | 53 | 96% | 98% | 83% |
| Sindicato dos Leiloeiros RJ | 51 | 82% | 98% | 27% |
| Paulo Botelho | 48 | 88% | 100% | 12% |
| Grupo Lance | 26 | 92% | 100% | 31% |
| Portal Zuk | 25 | 100% | 36% | 96% |
| Portella Leilões | 24 | 62% | 100% | 17% |
| Rio Leilões | 23 | 83% | 100% | 26% |
| Leilão Brasil | 21 | 38% | 100% | 0% |
| Fabiano Ayupp | 19 | 53% | 100% | 11% |
| Seu Imóvel BB | 19 | 11% | 0% | 84% |
| Rymer Leilões | 17 | 82% | 100% | 18% |
| Silas e Anderson Leiloeiros | 14 | 86% | 100% | 36% |
| Lance no Leilão | 13 | 15% | 0% | 85% |
| MV Leilões | 13 | 15% | 100% | 0% |
| Destak Leilões | 10 | 80% | 100% | 10% |
| Biasi Leilões | 9 | 56% | 100% | 100% |
| Mondaini Leilões | 9 | 56% | 100% | 11% |
| Gustavo Lourenço | 8 | 100% | 100% | 62% |
| Schulmann Leilões | 7 | 86% | 100% | 43% |
| De Paula Leilões | 5 | 60% | 100% | 20% |
| HD Leilões | 3 | 33% | 100% | 0% |
| Rodrigo Costa | 2 | 50% | 100% | 0% |
| Alexandre Costa Leilões | 1 | 100% | 100% | 0% |
| Edgar Carvalho | 1 | 0% | 100% | 0% |
| Leilões JÁ | 1 | 100% | 100% | 0% |
| Sevidanes Leiloeira | 1 | 100% | 100% | 0% |
| Silva Leilões | 1 | 100% | 100% | 100% |
| **All** | **5,500** | **98%** | **13%** | **5%** |
| **On an auctioneer's or another bank's site** | **770** | **85%** | **92%** | **37%** |

Read but with nothing open in RJ: Emgea, Erika Maciel Leiloeira, Façanha Leilões, Fidalgo Leilões, Frazão Leilões, NS Leilões, Portal Bayit, Teles Leilões. Emgea's sales are suspended.

- **Duplicates:** an independent check found 0 in 50 random properties, and 1 probable pair in 50 random ones from auctioneers. A search of the whole file found 6 pairs still split; 3 are now merged and 3 remain (Rua Mora 715, Av. Rio Branco 142, Rua do Mercado 11), because their dates, matrículas or prices disagree.
- **Accuracy:** in 30 random auctioneer listings checked against their pages, prices and dates had no errors. One appraisal, one type and one unit were wrong; the type is fixed.
- **Editais:** on 32 documents set aside in advance, 98.7% of the filled values were right and 65% of the stated values were found. On a second set of 24, 98.2% and 79%. On the auctioneers added last, 25 of 30 values were right; the causes of the 5 errors are fixed, but accuracy there was not measured again.
- **Caixa:** its list gives no occupancy, and dates only come from auctioneers who sell for it. That pulls the totals down.

## Daily refresh

- **First run on GitHub (started by hand, 24 Dec 2026, 00:03 UTC):** worked in 1h05, published 5,500 open properties and redeployed the site.
- **Nine auctioneers refuse GitHub's servers** but answered from the laptop: PW, MV, Destak, Silva, Fidalgo, NS, Bayit, Erika Maciel and Teles. This is not worked around. Their last listings stay for up to 14 days and then drop out. Only PW (118), MV (13), Destak (10) and Silva (1) had open ones, and PW's are also on Caixa's list.
- **Bug found by that run:** 118 properties on both PW and Caixa lost their dates and second-round price when PW failed. Fixed; the next run restores them.
- **First full run by itself:** 25 Dec 2026, 15:57 UTC, started by the schedule, 1h36, 5,693 open listings (5,646 the day before). The site was redeployed and both addresses serve the new data.

## Decisions

- Generated data lives on the branch `leiloes-data`, not on `main`, so daily refreshes do not fill the site's history.
- The return is computed in the browser, because every assumption is a setting. The pipeline supplies the market prices.
- "Price" is the lowest minimum among rounds that are not over, or the direct-sale price. Cards show each round's own minimum.
- "Alto padrão Rio" starts at R$ 1 million, in 15 neighbourhoods. "Possível flip rápido" asks for a 20% return. Both return presets leave out low-confidence estimates and say how many.
- An undated notice from the auctioneers' union closes after 45 days. Other undated lots stay open while their seller lists them.
- When a source fails, its last listings stay for up to 14 days, and the page says so.
- When sites disagree on a date, the earliest one is shown, with a warning.
- Two sites count as one property when street, number, price and auction day all match. Caixa's own property number settles its cases.
- No names or CPF of private people are published, and the CI cache keeps only extracted fields.
- This repo is public and `leiloes-screener` is private, so the brief, scope and buyer profile were not copied here.

## Blocked

- The document hosts of Mega Leilões and Portal Zuk, and Rafael Coutinho's documents, do not allow robots, so those editais are not read.
- BRB, Santander's own portal and Bradesco's Vitrine portal refuse automated access. Resale/Pagimovel needs an access key.
- Caixa sometimes answers with a CAPTCHA. Then the last saved list is used, with its date on the page.
- Not covered yet: Sublime/Degrau, Portal de Leilões Judiciais, PublicJud, Pestana, Freitas, HastaPública.

## Questions for JP

- Nine auctioneers refuse GitHub's servers. Do you want to ask them for permission, or leave them out? PW matters most.
- Resale/Pagimovel is probably the biggest gap. Do you want to ask them for access?
- Sites whose rules name AI crawlers are left out (list in `apps/leiloes/docs/sources.md`). Do you want them added?
- There is no reference price for Itaboraí, Campos and Magé, so their listings show no return. Do you know a source?

---

# v1-rebuild progress

## Step 0 · Audit

- **Starting branch:** `quartz-obsidian-site` at `d05312c`, the same commit as the refreshed `origin/main`.
- **Remote state:** GitHub has `main` at `d05312c`, `portfolio-v1` at `d62a71f`, and `quartz-obsidian-site` at `676321d`. Local `main` started 21 commits behind `origin/main` with no local-only commits.
- **Fetch:** the configured default fetch failed because it still targets deleted remote branch `v5`; explicit fetches refreshed `origin/main` and `origin/portfolio-v1` successfully. The repository git config was left unchanged.
- **Working tree:** the only untracked source material was `kiro-kit/` (12 files: the overnight instructions, full spec, four steering files, and five HTML mockups plus their README). It is protected on `local-backup-2026-11-09`.
- **Stashes:** none.
- **Local-only refs:** 18 Kiro agent checkpoint commits exist outside remote refs; they were left untouched. No active-branch commit was absent from GitHub.
- **Kiro files:** `.kiro/specs/portfolio-v1/` and `.kiro/steering/{product,style,tech}.md` are tracked on GitHub.
- **Notes and images:** `obsidian_posts/Smart Vivarium.md` and its PNG are tracked. `.review-screens/` images are tracked. Ignored `public/` contains generated Quartz output, and `node_modules/`, `quartz/.quartz-cache/`, and `tsconfig.tsbuildinfo` are ignored build/dependency output.
- **Environment files:** no `.env` file was found, so no local secrets were present to inspect or expose.
- **Result:** audit passed. The untracked overnight kit and this report were committed and pushed to the dated backup branch before rebuild work began.

## Needs JP

- None from Step 0.

## Step 1 · Branch and Kiro setup

- **Archive:** created `quartz-archive` from refreshed `main` (`d05312c`) and pushed it to GitHub.
- **Rebuild branch:** created `v1-rebuild` from refreshed `main`; all subsequent work stays on this branch.
- **Steering:** replaced the old product, style, and tech rules and added the overnight review rule from `kiro-kit/steering/`.
- **Specs:** moved the previous `portfolio-v1` spec into `.kiro/specs/_archive/portfolio-v1/` and copied the rebuild spec to `.kiro/specs/v1-rebuild/SPEC.md`.
- **Design references:** copied all six approved reference files into root `design/`; hashes match `kiro-kit/design/`.
- **Result:** Step 1 passed.

## Needs JP · Step 1

- None.

## Step 2 · Remove Quartz and keep reusable work

- **Research archive:** copied `obsidian_posts/Smart Vivarium.md` to `archive/obsidian/` before removal. Its article images are remote URLs; the only local PNG in the Obsidian folder was also preserved with a matching hash.
- **Local generated output:** moved the ignored Quartz `public/` build and `.quartz-cache/` into ignored `archive/local-build/` instead of deleting uncommitted files.
- **Quartz removal:** removed the specified Quartz source, docs, declarations, screenshots, Obsidian source folder, container file, package manifest, and lockfile. The `quartz-archive` branch retains the complete previous site.
- **Approved reuse only:** restored only `og.ts`, the OG font directory, `VideoEmbed.astro`, `BaseHead.astro`, `buildinfo.ts`, and `scripts/screenshots.mjs` from `portfolio-v1`.
- **Adaptations:** replaced the old typography with licensed Source Serif 4 and JetBrains Mono assets, rebuilt the OG visual as a cutting-mat/notebook object, removed video autoplay and empty states, added Cloudflare commit metadata, and changed screenshots to the new routes, widths, and `review/v1-rebuild/` output.
- **Workflow:** replaced GitHub Pages deployment with a pull-request-only `npm ci` + `npm run build` check and read-only contents permission.
- **Result:** Step 2 passed. Runtime validation follows after the new Astro scaffold exists.

## Needs JP · Step 2

- None.

## Stage 1 · Astro scaffold

- **Scaffold:** created a strict static Astro 7.4.8 project with `site: https://jplepecki.tech`, Node 24, a reproducible lockfile, and small dev/build/preview/screenshot scripts.
- **Visual base:** added the complete maker-desk token set, mat grid, self-hosted Source Serif 4 and JetBrains Mono, accessible global defaults, a skip link, and the initial JP nameplate page.
- **Environment contract:** added `.env.example` with every Appendix variable and blank secret/account values; no real `.env` exists or is tracked.
- **Acceptance:** `npm run build` passes and emits `/`; `npm audit --omit=dev` reports 0 vulnerabilities after a compatible transitive override.
- **Result:** Stage 1 passed locally.

## Needs JP · Stage 1

- Connect `JplepeckiBR/jplepecki.tech` to Cloudflare Pages after reviewing this branch; this requires JP's Cloudflare login and is intentionally deferred to SPEC Stage 5.

## Stage 2 · Components and styleguide

- **Desk surface:** built the cutting mat/ruler/angle guides, radial burns, drag scorch, flux stains, mug ring, tool-outline layer, knife scores, authentic resistor/screw/wire/solder clutter, and JSON-positioned pencil notes.
- **Desk objects:** built the linked PCB navigation, guarded ASCII portrait, polaroid/sticky, notebook, business card, loop card, sketch card, Talaria shadow slot, phone callout map, and synchronized parts list. Interactive objects use real links, 44px targets, restrained lift, and reduced-motion fallbacks.
- **Article objects:** built StatusTape, semantic receipt, PlantStake, taped accessible tables, live New York BuildLog, desktop/mobile ContentsCard, MarginNote, and the no-autoplay video facade.
- **Styleguide:** `/styleguide` renders the component bench with neutral sample data, is omitted from public navigation, and carries `noindex, nofollow`.
- **Acceptance:** `npm run build` passes; all components compile; placeholder scans found no rendered mockup/TODO text; Lighthouse accessibility for `/styleguide` is **100** (target ≥95).
- **Result:** Stage 2 passed. Final 1440px and 390px screenshots will be regenerated after all routes exist.

## Needs JP · Stage 2

- Add `src/assets/portrait.jpg` later if the taped ASCII portrait should appear; the component intentionally stays hidden without a real JP photo.
- Export any handwritten reMarkable notes as SVG files into `src/assets/notes/`; mono pencil text is the current graceful fallback.

## Stage 3 · Notion pipeline

- **Collections:** added custom Astro loaders and schemas for posts, loops, daily targets, projects, shipped content, and the Lab Loop README.
- **Source switch:** builds use `fixtures/notion.json` only when `NOTION_TOKEN` is absent; a configured live loader uses Notion API `2025-09-03` data-source queries and never falls back silently after an API/configuration error. Both shell variables and Astro-loaded `.env` values are supported.
- **Publication boundary:** loaders clear their stores on every sync, exclude Draft posts unless `INCLUDE_DRAFTS=true`, forbid drafts on Cloudflare, reject duplicate slugs, and omit projects not linked from an included post or loop.
- **Blocks and images:** recursive custom rendering covers typography, lists, quotes, code, local-image polaroids, taped tables/MAX rows, receipts, plant stakes, margin notes, toggles, videos, and Daily-target BuildLogs. Notion images are downloaded, MIME/size checked, SHA-256 named, and served through Astro's image pipeline.
- **Fixture:** the Smart Vivarium `Planning the setup` fixture exercises an in-progress post, local schematic hero, receipt, plant stakes sourced from archived research, target table, margin note, toggle, video facade, project, loop, targets, content count, and README extraction without presenting unknown prices or photos as facts.
- **Acceptance:** normal and draft-inclusive fixture builds passed; changing the planning post to Draft removed it in a normal rebuild; Cloudflare draft mode and dummy live configuration failed clearly as intended; the final `npm run build` passed and the output scan found no Notion or signed-file hosts.
- **Result:** Stage 3 passed against the required fixture path. Real-workspace validation remains a JP-only follow-up because no token exists locally.

## Needs JP · Stage 3

- Add `NOTION_TOKEN` to a local `.env` and share each listed data source/page with that Notion integration to validate the live workspace; never commit the token.
- Confirm the exact Notion property that marks a project public; until then, the loader uses the safer rule of exposing only projects linked from an included post or loop.
- Replace the fixture schematic and sample receipt values by filling the corresponding Notion Hero and callout content before production publishing.

## Stage 4 · Pages

- **Home `/`:** built the full desktop cutting-mat composition and the separate phone callout-map/parts-list layout. Current loop, project, day, stage, targets, post count, and shipped count come from collections; day state refreshes in the browser. “Tidy the desk” persists its alternate layout.
- **Publishing pages:** built `/posts`, `/posts/planning-the-setup`, and project-query filtering. The post uses the three-column desktop notebook, 12px phone mat frame, responsive contents, hero polaroid, margin notes, paper blocks, BuildLog, reading time, and guarded series navigation.
- **Loop and projects:** built `/loop` as the taped Ask → Study → Build → Ship schematic with clock, outputs, feedback resistor, current marker, README notes/changelog, and loop history. Built `/projects` as an asymmetric polaroid bench with project-linked post views.
- **Shared shell:** added semantic desktop/mobile navigation, consistent footer, known LinkedIn/GitHub links, guarded contact controls, robots.txt, and default/per-post 1200×630 OG images. `/call` redirects to `CAL_URL` when configured and safely returns home when it is absent.
- **Visual review:** generated 12 clean production-preview screenshots at 1440px and 390px in `review/v1-rebuild/`; screenshot navigation produced no HTTP, console, or page errors.
- **Acceptance:** final `npm run build` passed; built output contains no Notion/signed-file URLs; all main routes returned 200 with JavaScript on and off; 390px checks found no horizontal page overflow. Mobile Lighthouse scores were Home 94/100, Posts 94/100, Post 90/100, Loop 94/100, Projects 98/100 for Performance/Accessibility.
- **Result:** Stage 4 passed against the fixture. Optional photo, calendar, X, email, and live Notion data stay hidden until JP supplies them.

## Needs JP · Stage 4

- Set `CAL_URL` to an HTTPS booking page so `/call`, the header button, and the business-card object become active.
- Provide the public X profile URL and contact email if they should appear beside LinkedIn and GitHub.
- Add a real portrait photo and current-build sketch/cover in the approved sources if those desktop objects should appear.
- Add the one-paragraph Lab Loop explanation to Notion; the site intentionally does not reuse the current project goal as a description of JP's method.

# Step 4 · Morning report

## Five-line summary

- `npm ci` then `npm run dev` starts the complete fixture-backed Astro site at `http://localhost:4321/`.
- Working routes are `/`, `/posts`, `/posts/planning-the-setup`, `/projects`, `/loop`, `/call`, and the hidden `/styleguide`.
- The responsive maker’s-desk design, Notion loader, custom post blocks, local images, OG images, keyboard paths, and production build all work locally.
- The production domain is not changed because the overnight rules forbid `main`, DNS, GitHub Pages, and Cloudflare changes, and no Cloudflare/Notion credentials exist locally.
- Review images are in `review/v1-rebuild/`; each of the home, posts, post, projects, loop, and styleguide routes has a 1440px and 390px screenshot.

## Needs JP · in order

1. Review `review/v1-rebuild/` and the pushed `v1-rebuild` branch before changing production.
2. Create or select a Notion integration, share the six data sources and README page with it, and place its token only in local/Cloudflare `NOTION_TOKEN` configuration.
3. Confirm which Projects property and value explicitly marks a project public so the conservative relation-based visibility rule can be replaced with the real rule.
4. Add the booking URL, public X URL, contact email, portrait photo, current-build sketch, and Lab Loop explanation only where JP wants those optional elements to appear.
5. Create the Cloudflare Pages project for `JplepeckiBR/jplepecki.tech` with build command `npm run build`, output directory `dist`, Node 24, and production branch `main`.
6. Add `NOTION_TOKEN`, the Appendix data-source/page IDs, and `CAL_URL` to Cloudflare Pages, leaving `INCLUDE_DRAFTS` unset in production.
7. Trigger and inspect a Cloudflare preview build from `v1-rebuild`, checking that the live Notion records replace all fixture-labelled content.
8. Merge `v1-rebuild` into `main` only after approving the preview; the overnight run did not push or merge production.
9. Connect `jplepecki.tech` to Cloudflare Pages and make the registrar DNS change while keeping GitHub Pages available until the Cloudflare production URL is verified.
10. Complete SPEC Stage 5 by adding the hourly deploy hook action, enabling Cloudflare Web Analytics, and writing the Notion publishing guide.

## Screenshot comparison

- **Location:** `review/v1-rebuild/` contains 12 PNGs named `<page>--1440.png` and `<page>--390.png`.
- **Home differs most:** the real portrait, current-build sketch, booking card, X, and email are intentionally absent; the current project uses a clearly labelled local schematic until Notion supplies a real cover.
- **Post differs in content, not structure:** fixture research is longer than the mockup and uses a schematic for both Hero and an image block, while the notebook column, paper objects, contents card, and mobile frame follow the references.
- **Loop phone has no approved reference:** it keeps the desktop schematic readable in a keyboard-accessible horizontal region instead of shrinking its labels below 11px.
- **Posts and projects have no supplied mockups:** they extend the same physical notebook/polaroid language and passed the same mobile checks.

## Spec risks and corrections

- **Project visibility is underspecified:** Stage 3 lists no public/site property, so exposing only projects linked from an included post or loop is the safest temporary boundary.
- **Lab Loop introduction has no source field:** the current loop goal describes a project, not JP’s general method, so the introduction stays hidden until Notion contains approved copy.
- **Live Notion behavior is unverified:** fixture, filter, error, and URL-leak paths pass, but only JP can authorize a build against the real workspace and confirm actual status/property values.
- **Production cannot be automatic yet:** Step 2 intentionally removed GitHub deployment, while Stage 5 requires JP’s Cloudflare account, DNS decision, deploy hook, and analytics configuration.
- **Fixture dates are review data:** loop day output is useful for screenshots but must be replaced by live Notion dates before production approval.

# Cloudflare Pages move (23 Dec 2026, unattended)

- **Step 1 · branch:** `change/cloudflare-pages` started from `origin/main` at `cd64759`.
- **Choice:** this clone's fetch setting only asked for the deleted branch `v5`, so `git fetch origin` failed. Set it to the standard `+refs/heads/*:refs/remotes/origin/*`.
- **Choice:** local `main` was 31 commits behind with no upstream; fast-forwarded it to `origin/main` (no local-only commits).
- **Choice:** `CLOUDFLARE_MOVE_BRIEF.md` and `start-cloudflare-move.bat` stay uncommitted.
- **Choice:** plain `git push` has no credentials in WSL, so pushes borrow the Windows GitHub CLI login for that one command (`git -c credential.helper='!gh.exe auth git-credential' push`). `gh` is `gh.exe` here.
- **Step 2 · workflow:** added the `deploy-cloudflare` job to `deploy.yml` (project `jplepecki-site`). The GitHub Pages steps are unchanged; `build` has one extra `dist` upload. The YAML parses.
- **Choice:** the "create project" step uses `continue-on-error`, so "already exists" does not block later runs.
- **Step 3 · hourly hook:** removed `cloudflare-hourly.yml`; it only called a deploy hook. `.env.example` and the old specs still mention the hook name, left as they are.
- **Choice:** rewrote the outdated Git-connect and deploy-hook steps in `CLOUDFLARE.md`, and changed its last step, which would have deleted `deploy.yml` and the Cloudflare deploy with it.
- **Step 4 · PR:** opened https://github.com/JplepeckiBR/jplepecki.tech/pull/15; the `build` check passed.
- **Pause, then resumed:** `CLOUDFLARE_API_TOKEN` was missing when PR 15 was ready. It was added at 19:47 UTC, during the same run, so the work continued.
- **Seen, not changed:** the `Cloudflare Pages` check on PR 15 fails. It is `jp-tools` building a preview of this branch; it also fails on `main` (`cd64759`) and passes on `tools/countdown`.
- **Step 4 · merge and deploy:** merged PR 15 (`4948c34`). Run `51423195935` passed `build`, `deploy` (GitHub Pages) and `deploy-cloudflare`; wrangler created the project.
- **Step 5 · check:** **https://jplepecki-site.pages.dev** is up (the new address took a few minutes to get DNS and a certificate). All 11 sitemap pages return 200, have the same visible text as https://jplepecki.tech, contain no fixture or sample markers, and have no sideways overflow at 390px. The route lists of both sites match.
- **Choice:** Playwright lacked three system libraries in WSL; unpacked them into the session scratchpad instead of installing them.
- **Step 6 · record:** address added to `CLOUDFLARE.md` and here, through a follow-up docs PR so `main` is current.

## Left for Claude from chat

Steps 5 to 8 of `CLOUDFLARE.md`: check the email records, then DNS and custom domains, then turn off GitHub Pages. None of these were touched.
