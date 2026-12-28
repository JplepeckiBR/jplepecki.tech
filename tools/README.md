# jplepecki.tech tools

Small private apps for running jplepecki.tech, served from **tools.jplepecki.tech** as a separate
Cloudflare Pages project. The main site stays static; anything that needs a login, secrets, a
database or a server-side rule lives here.

| Tool | Admin | Public |
| --- | --- | --- |
| Countdown (time-locked envelopes with photos and videos) | `/admin/` | `/l/<SECRET_PATH>` only |
| Call requests (purpose and details from jplepecki.tech/call) | `/admin/#calls` | `POST /api/call`, `POST /api/call-visit` |

## How the countdown stays locked

- The **server** decides whether an envelope is open (`functions/api/her`). The countdown in her
  browser is decoration; the page source never contains locked messages or video links.
- Photos and videos live in R2, one row each in the `media` table (any number per envelope, ordered by
  `position`). `functions/media` streams them only with a signed token, valid 12 to 24 hours, that is
  issued after the unlock time and password check. Range requests are supported (iPhone Safari needs them).
- Uploads: up to 4 parts at once (`admin.js`), and big videos are shrunk to 1080p on the phone while
  they upload (`public/admin/shrink.js`, using Mediabunny in `public/admin/vendor/`). If shrinking
  isn't possible or fails, the original goes up.
- The secret link is 128 bits of randomness. A wrong key returns the same 404 as any missing page.
  Everything sends `noindex`, and `robots.txt` disallows all.
- Admin is a single password, chosen on the first visit to `/admin/` and stored as a PBKDF2 hash in D1
  (or set `ADMIN_PASSWORD` as a Cloudflare secret to override). Signing in gives an HttpOnly,
  SameSite=Strict signed cookie for 45 days. 8 failed logins in 15 minutes locks login for 15 minutes.
- **Forgot the admin password:** in the D1 console run `DELETE FROM settings WHERE key = '_admin_hash';`
  and visit `/admin/` again to choose a new one. Envelopes and the secret link are not affected.
- Every visit (max one per 20 min), early try, wrong password and first open is logged with time,
  what she typed and a rough device label. See the Activity tab.
- Unlock times are entered and shown in **Boston time** (`HER_TZ` in `admin.js`), wherever JP edits from.

## Layout

```
functions/          Cloudflare Pages Functions (server)
  api/her/          her API (needs x-key header = SECRET_PATH)
  api/admin/        admin API (cookie session)
  api/call.js       saves the jplepecki.tech/call form, then redirects to the booking calendar
  api/call-visit.js anonymous totals for /call, plus visit details for people who tick the sharing box (kept 90 days)
  media/            signed photo/video streaming from R2
  l/[key].js        the secret link
lib/core.js         shared helpers (HMAC tokens, cookies)
migrations/         D1 schema
public/             static files (admin UI, her page, fonts)
```

## Bindings and secrets

- D1 database `jp-tools` → binding `DB` (tables are created automatically on the first request)
- R2 bucket `jp-tools-media` → binding `MEDIA`
- No secrets to set. On first run the app generates the secret link key (`_secret_path`) and the
  signing secret (`_session_secret`) and keeps them in D1's `settings` table. Never delete
  `_secret_path` once the QR is printed: the printed code would stop working.
  `SECRET_PATH`, `SESSION_SECRET` and `ADMIN_PASSWORD` env vars still override, if ever needed.

## Run locally

```bash
cd tools
npm ci
npx wrangler pages dev public
```

Open http://localhost:8788/admin/, choose a password, and get her link from the Link & QR tab.

## Deploy

Cloudflare Pages Git integration: project `jp-tools`, production branch `tools/countdown`, root directory
`tools`, no build command, output `public`. Every push to `tools/countdown` deploys. See `docs/HOSTING-PLAN.md`.
