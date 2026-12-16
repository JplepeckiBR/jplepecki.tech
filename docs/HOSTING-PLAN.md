# Hosting plan: tools live, then jplepecki.tech moves to Cloudflare

Written 2026-12-16 for a Claude session running **on JP's computer** (terminal + browser).
JP's rule: he gives instructions, Claude does the work. JP only types his own passwords/2FA codes,
approves account creation and permission screens, and adds a payment card if Cloudflare asks for one.
Claude never types passwords or card numbers.

**Deadline: Phase A must be done before JP flies on Dec 21, 2026.** Phase B can wait.

## Current state (checked 2026-12-16)

- `jplepecki.tech` A records → `185.199.108-111.153` (GitHub Pages). `deploy.yml` deploys to GitHub Pages hourly.
- Nameservers: `tech-domains.{venus,mars,earth,mercury}.orderbox-dns.com` (get.tech / Namify registrar DNS).
- Email: Titan Mail (`jpl@jplepecki.tech`) → MX and TXT records live in the registrar DNS.
- Countdown tool is on branch `tools/countdown`, folder `tools/`. Tested locally: time lock, passwords,
  jokes, activity log, 23 MB chunked upload, range streaming, phone layout at 375px.
- Planned Cloudflare names: Pages project `jp-tools`, D1 `jp-tools`, R2 bucket `jp-tools-media`.

---

## Phase A: countdown live at tools.jplepecki.tech (about 30 min)

Works with the current registrar DNS. Only needs one CNAME.

1. **Cloudflare account.** Open https://dash.cloudflare.com/sign-up. JP picks the email and types the
   password, then verifies the email. If he already has an account, just sign in.
2. **Enable R2.** Dashboard → R2 Object Storage → Purchase/Enable. Cloudflare asks for a payment method
   even on the free tier (10 GB storage free, no egress fees). **JP adds the card himself.**
3. **Wrangler login.** In `C:\Users\joaol\code\jplepecki.tech\tools` (clone/pull the repo there first,
   `git checkout tools/countdown`):
   ```powershell
   npm ci
   npx wrangler login      # browser opens, JP clicks Allow
   ```
4. **Database:**
   ```powershell
   npx wrangler d1 create jp-tools
   ```
   Put the printed `database_id` into `tools/wrangler.toml`, commit, push. Then
   `npx wrangler d1 migrations apply jp-tools --remote`.
5. **Storage:** `npx wrangler r2 bucket create jp-tools-media`
6. **Project + secrets:**
   ```powershell
   npx wrangler pages project create jp-tools --production-branch main
   npx wrangler pages secret put SECRET_PATH --project-name jp-tools
   npx wrangler pages secret put ADMIN_PASSWORD --project-name jp-tools
   npx wrangler pages secret put SESSION_SECRET --project-name jp-tools
   ```
   - `SECRET_PATH` and `SESSION_SECRET`: generate each with
     `node -e "console.log(require('crypto').randomBytes(16).toString('base64url'))"`. Never commit them.
   - `ADMIN_PASSWORD`: **JP types it himself** into the prompt. He saves it in his password manager.
   - Never change `SECRET_PATH` after the QR is printed: the printed code would stop working.
7. **Deploy:** `npm run deploy` (in `tools/`). Check `https://jp-tools.pages.dev/admin/` loads.
8. **Custom domain.** Dashboard → Workers & Pages → jp-tools → Custom domains → add `tools.jplepecki.tech`.
   Then at the registrar DNS panel (get.tech → manage domain → DNS; **JP signs in**) add
   `CNAME tools → jp-tools.pages.dev`. Wait until the custom domain shows **Active** (minutes to an hour).
   *If Phase B is done first, skip the registrar step: Cloudflare adds the record itself.*
9. **Check on JP's phone, over mobile data, not wifi:**
   - Sign in at `https://tools.jplepecki.tech/admin/`, create the envelopes with the planner
     (first one = takeoff time in **Boston time**), set passwords, write the page note.
   - Upload a short test video from the camera roll; play it back in the editor.
   - Open the secret link in a private tab: locked envelopes show only title and countdown; try a
     password early → joke + entry in Activity. Make a test envelope that opens in 2 minutes, open it,
     check the video plays. Delete the test envelope.
   - `https://tools.jplepecki.tech/l/wrong` must be a 404.
10. **Print the QR:** Link & QR tab → Download SVG → print at 4 cm or larger. Scan the printout with a
    second phone before wrapping it.
11. Open a PR `tools/countdown` → `main` and merge it (doesn't affect the GitHub Pages site; `tools/`
    is excluded from the Astro build and tsconfig).

**Video tip for JP:** iPhone Settings → Camera → Formats → *Most Compatible* records H.264, which plays
on every browser. HEVC (*High Efficiency*) plays in Safari but may not in Chrome or Android. Keep the
screen on during uploads: iOS pauses them when it locks.

---

## Phase B: move jplepecki.tech from GitHub Pages to Cloudflare Pages (about 1 hour)

Why: GitHub Pages serves static files only. Cloudflare Pages adds a preview URL for every branch,
server Functions, D1/R2, DNS and analytics in one free account, which is what the tools need.
It's also what `.kiro/steering/tech.md` already says the site runs on.

**Biggest risk: email.** If Titan's MX/TXT records don't come across exactly, jpl@jplepecki.tech stops
receiving mail without any error. Steps 1 and 6 exist to prevent that.

1. **Snapshot current DNS.** In the registrar DNS panel (JP signs in), screenshot/copy **every** record.
   Expect: 4× A → GitHub, CNAME `www`, MX `mx1.titan.email` / `mx2.titan.email`, TXT SPF with
   `include:spf.titan.email`, a DKIM TXT (`titan1._domainkey` or similar), any verification TXTs, and
   `CNAME tools` from Phase A. Save the list into this file under "DNS snapshot".
2. **Add the zone.** Cloudflare → Add a site → `jplepecki.tech` → Free plan. Compare the imported records
   to the snapshot, one by one. Add anything missing. MX and TXT records must be **DNS only** (grey cloud).
3. **Main-site Pages project (Git integration).** Workers & Pages → Create → Pages → Connect to Git →
   `JplepeckiBR/jplepecki.tech` (**JP approves the GitHub permission screen**).
   - Production branch `main`, build command `npm run build`, output `dist`, root `/`.
   - Env vars (Production): `NOTION_DS_*`, `NOTION_PAGE_README`, `CAL_URL` (values in `.env.example`
     and the repo's GitHub Actions variables), `INCLUDE_DRAFTS=false`, and secret `NOTION_TOKEN`.
     GitHub never shows saved secrets again: get the token from https://www.notion.so/my-integrations
     (JP signs in) → the site's integration → copy the Internal Integration Secret.
   - Node version comes from `.node-version`.
   - Check the `*.pages.dev` build looks identical to the live site before going further.
4. **Deploy hook.** Pages project → Settings → Builds → Deploy hooks → create `hourly-notion`. Save the
   URL as GitHub repo secret `CF_DEPLOY_HOOK_URL` (repo → Settings → Secrets → Actions).
5. **Merge branch `change/cloudflare-hosting`.** It replaces `deploy.yml` with an hourly job that calls
   the deploy hook instead of deploying to GitHub Pages. Merge only after step 4.
6. **Switch nameservers.** **Ask JP for a clear yes first**, showing him the record comparison from
   step 2. Registrar panel → Nameservers → replace the 4 orderbox servers with the 2 Cloudflare gives.
   Wait for the zone to turn Active (usually under an hour, can take up to 24h).
7. **Point the domain at Pages.** Main project → Custom domains → add `jplepecki.tech` and
   `www.jplepecki.tech`. Delete the 4 GitHub A records when Cloudflare asks. Confirm HTTPS works.
8. **Turn off GitHub Pages:** repo → Settings → Pages → unpublish. Remove the `CNAME` file if the repo has one.
9. **Verify:**
   - `https://jplepecki.tech`, `https://www.jplepecki.tech`, `https://tools.jplepecki.tech/admin/` all load.
   - Send an email **to** jpl@jplepecki.tech from Gmail and **from** it to Gmail. Both must arrive.
   - Next hourly run of the workflow shows a successful deploy hook call.

**Rollback:** put the 4 orderbox nameservers back at the registrar. The old records are still there,
so GitHub Pages and email come back as DNS caches expire.

## Later

- Move `tools` deploys to Git integration too (Pages project with root dir `tools`, no build command,
  output `public`) so pushes deploy automatically.
- Cloudflare Web Analytics for the main site (in tech.md).

## DNS snapshot

_(fill in during Phase B step 1)_
