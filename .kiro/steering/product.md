# Product — jplepecki.tech

Personal site of João Pedro "JP" Lepecki, a self-taught maker working on embedded systems and hardware.
The site is the deeper, more technical home behind his posts on X. Visitors: his X followers, people
arriving from his projects, and later investors.

Visitors should leave thinking he is self-taught, deeply technical, hardworking and good at engineering
decisions. The site never says this. The work and the details show it.

## Content rules (hard constraints)

- NEVER invent facts, numbers, quotes, dates or opinions about JP, and never write text in his voice.
  Missing content is a `TODO(JP): …` in code or a `[BRACKETED PLACEHOLDER]` in mockups. Neither may
  ever render on the live site: empty or placeholder sections are hidden.
- All published content comes from Notion or from /admin (files in `src/content/`). Do not hardcode posts or project write-ups.
- While `loopsPaused` is on in `src/content/site/settings.json`, nothing on the site mentions lab loops.
- Do not mention JP's family or family businesses.
- Do not describe him as a "business student who builds" or a "walking contradiction". His only
  self-description is "Proudly a maker."
- Projects shown publicly: only what Notion marks for the site ("On site"). Each one sits on the home
  mat as its own drawn object. Talaria has a page since Dec 2026. Never show firmware, and nothing
  about investors or partners.
- Videos are embedded from external URLs, never committed.
- No secrets in the repo. Real values live in Cloudflare and GitHub secrets only.
