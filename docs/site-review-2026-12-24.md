# Site review, 24 Dec 2026

Branch `redesign/workbench-v2`. Nothing here is on jplepecki.tech until the branch is merged.
Backup of the live site: tag `backup/2026-12-24-before-workbench-v2` (the exact commit that was live).

![Home after](../review/workbench-v2/home--1440.png)

Before: [home-before--1440.png](../review/workbench-v2/home-before--1440.png) · Other pages: [pages.png](../review/workbench-v2/pages.png)

## 1. What changed on the branch

| Change | Where |
|---|---|
| Talaria and Leilões Screener are objects on the mat, each with its own drawing and tag | `ProjectSpecimen.astro`, `home-desk.json`, `project-art.ts` |
| U3 on the board is a real chip (Talaria) instead of "DNP" | `PcbNav.astro` |
| Phone home: both projects in the parts list and on the small map | `index.astro`, `CalloutMap.astro` |
| Leilões project page links to the tool and its docs, with a screenshot | `projects/[slug].astro` |
| One lamp: warm light pool, dark corners, grain, shadows all falling the same way | `Mat.astro`, `tokens.css` |
| Handwriting: drop `<note-id>.svg` from the reMarkable in `src/assets/notes/` and it replaces the typed note | `assets/notes/README.md` |
| Security headers for the main site | `public/_headers` |

To undo everything: do not merge. To undo after merging: `git revert` the merge, or redeploy the tag.

## 2. Security

The security findings are not kept in this public repository. They were sent to JP directly.

## 3. Design direction

The idea stays: **a real bench, seen from above, and everything on it is something you made.**
What made it look like a cartoon was flat, even lighting and typed "handwriting". The direction:

1. **One light.** Done on this branch. Next step is per-object highlights on the lamp side.
2. **Your hand.** Every pencil note becomes a reMarkable scribble. Also: handwritten post titles on the notebook page, margin doodles on posts, arrows pointing at the projects.
3. **Real things, photographed.** Replace drawings with cut-out photos of the real object, treated like the riso sticker (two inks, grain). First candidates: the lace pod, the vivarium sensor board, your calipers.
4. **The mat fills up.** Each finished project leaves an object. Planned ones are dashed footprints, so an empty outline is a visible debt.
5. **Wear that is true.** Burn marks and knife scores only where a project put them; a date pencilled beside each.

Rules that keep it uniform: one accent colour (amber, current state only), two fonts, rotation under 3°, shadows down-right, long text only on paper or notebook pages.

## 4. Making it easy to build the portfolio

| Idea | What it gives you | Effort |
|---|---|---|
| Dashed footprints from Notion: `Backlog` + "On site" = outline on the mat | The next project stares at you until it is built | 2 h (me) |
| "Shipped" strip on the home page: last 8 things published, with dates | Gaps become visible | 2 h (me) |
| Project page template in Notion: What it is, Why, 3 photos, 1 video, What I learned | A project is "publishable" when 5 boxes are filled | 1 h (me) |
| New-project checklist: Notion row, slug, drawing, slot | Adding a project stops needing a design session | written in `style.md`; drawing is still me |
| Photo-to-sticker tool (your portrait-filters repo) for project photos | One consistent image style without design work | half a day (me) |

## 5. To-do for you

**Needs your hand (10 to 40 minutes each)**

- [ ] reMarkable: rewrite the three mat notes (`humidity-thresholds`, `resistor-check`, `temperature-limit`), export SVG, send them or drop them in `src/assets/notes/`.
- [ ] reMarkable: write the words "Talaria", "Leilões", "Smart Vivarium", "posts", "how I work" once each, for labels.
- [ ] One doodle per project (a shoe, a gecko, a house). Rough is better.
- [ ] Photo of the lace pod and of the vivarium sensor, from straight above, on a plain surface.
- [ ] Reword the two project descriptions in Notion in your own words (I took them from your README and your tools page).

**Small builds that would look good on the mat (2 to 3 days each)**

- [ ] **Bench clock**: ESP32 + e-paper showing loop day and next target. Sits on your real desk and on the mat.
- [ ] **RF sniffer**: an SDR dongle logging 433 MHz devices, with a waterfall image as the post.
- [ ] **Soil probe v0**: capacitive moisture + temperature probe logging to an SD card. First step of the farm soil tool, and an open-source release.
- [ ] **Gecko scale perch**: the FSR weighing perch from your vivarium backlog. Unblocked on 21 Jan.

## 6. Questions

1. Lighting: more of it (stronger lamp, deeper shadows) or is this the level?
2. Photos of real objects replacing drawings: yes, mixed, or keep everything drawn?
3. Smart Vivarium is still "on the bench, day 14/14". Mark it paused until 21 Jan, or leave it?
4. Is Talaria the next lab loop? If yes it takes the big slot top right.
5. Which of the four small builds do you want first?
