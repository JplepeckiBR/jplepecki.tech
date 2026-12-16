# jplepecki.tech tools

Small private apps for running jplepecki.tech, served from **tools.jplepecki.tech** as a separate
Cloudflare Pages project. The main site stays static; anything that needs a login, secrets, a
database or a server-side rule lives here.

| Tool | Admin | Public |
| --- | --- | --- |
| Countdown (time-locked envelopes with video) | `/admin/` | `/l/<SECRET_PATH>` only |

## How the countdown stays locked

- The **server** decides whether an envelope is open (`functions/api/her`). The countdown in her
  browser is decoration; the page source never contains locked messages or video links.
- Videos live in R2 and are streamed by `functions/media` only with a 12-hour signed token that is
  issued after the unlock time and password check. Range requests are supported (iPhone Safari needs them).
- The secret link is 128 bits of randomness. A wrong key returns the same 404 as any missing page.
  Everything sends `noindex`, and `robots.txt` disallows all.
- Admin is a single password (`ADMIN_PASSWORD`) → HttpOnly, SameSite=Strict signed cookie for 45 days.
  8 failed logins in 15 minutes locks login for 15 minutes.
- Every visit (max one per 20 min), early try, wrong password and first open is logged with time,
  what she typed and a rough device label. See the Activity tab.
- Unlock times are entered and shown in **Boston time** (`HER_TZ` in `admin.js`), wherever JP edits from.

## Layout

```
functions/          Cloudflare Pages Functions (server)
  api/her/          her API (needs x-key header = SECRET_PATH)
  api/admin/        admin API (cookie session)
  media/            signed video streaming from R2
  l/[key].js        the secret link
lib/core.js         shared helpers (HMAC tokens, cookies)
migrations/         D1 schema
public/             static files (admin UI, her page, fonts)
```

## Bindings and secrets

- D1 database `jp-tools` → binding `DB`
- R2 bucket `jp-tools-media` → binding `MEDIA`
- Secrets: `SECRET_PATH`, `ADMIN_PASSWORD`, `SESSION_SECRET` (each 12+ chars;
  generate with `node -e "console.log(require('crypto').randomBytes(16).toString('base64url'))"`)

## Run locally

```bash
cd tools
npm ci
cp .dev.vars.example .dev.vars
npx wrangler d1 migrations apply jp-tools --local
npx wrangler pages dev public
```

Admin: http://localhost:8788/admin/ · her page: http://localhost:8788/l/localtestkey_abcdefghijklmnop

## Deploy

See `docs/HOSTING-PLAN.md` at the repo root for first-time setup. After that:

```bash
cd tools && npx wrangler pages deploy public --project-name jp-tools --branch main
```
