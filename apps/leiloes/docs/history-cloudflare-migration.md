# Moving to Cloudflare

Written 22 Dec 2026.

## Where each service is today, and where it goes

| Service | Today | Target | Notes |
|---|---|---|---|
| jplepecki.tech (site and `/tools`) | GitHub Pages | Cloudflare Pages | Static; moves unchanged |
| Hourly rebuild for Notion content | GitHub Actions cron | Same cron calling a Pages deploy hook | Workflow already in the site repo, idle until the secret exists |
| Web analytics | none confirmed | Cloudflare Web Analytics | One toggle once the site is on Pages |
| DNS | .tech Domains | Cloudflare (nameserver change) | Needed for the bare domain on Pages |
| Email (Titan) | .tech Domains DNS | Stays on Titan; only the DNS records move | MX, SPF and DKIM must be copied first |
| Scraper (Python) | Laptop | GitHub Actions on a schedule | **Cannot run on Pages**, which only serves files and small JavaScript functions |
| Listings data | JSON committed to the site repo by hand | Scheduled job updates it | Needs one access key, see below |
| Password area, dossiers, saved deals (v1) | not built | Pages Functions + D1 database, Cloudflare Access for login | |
| WhatsApp alerts (v1) | not built | A small always-on server (Oracle or Hetzner) | **Cannot run on Cloudflare Pages** |

So "everything on Pages" is not possible: the scraper and WhatsApp need somewhere to run code for minutes or permanently.

## Phases

1. **Now (done):** tool live on GitHub Pages.
2. **Fix the Cloudflare build.** A Pages project named `jp-tools` is already connected to the site repo, and its first
   build failed. The log is in the Cloudflare dashboard.
3. **Get the `.pages.dev` address right:** environment variables and deploy hook.
4. **Move DNS and the domain.** Steps in `CLOUDFLARE.md` in the site repo. GitHub Pages keeps serving until the end.
5. **Retire GitHub Pages:** delete `deploy.yml`, turn Pages off.
6. **Automatic data refresh:** schedule the scrape and let it update the site's data file.
7. **v1:** login, dossiers, alerts.

## What needs JP

| When | Action |
|---|---|
| Phase 2 | Paste the `jp-tools` build log, or run `! npx wrangler login` on the laptop so Claude can read it |
| Phase 3 | Enter `NOTION_TOKEN` in Cloudflare (GitHub does not let secrets be read back) |
| Phase 4 | Change the nameservers at .tech Domains |
| Phase 6 | Approve a write key that lets the scraper repo update the site repo |

## Risks

- **Email:** a missed DNS record stops mail. Compare the .tech Domains panel with Cloudflare line by line.
- **Deploying sample content:** the build stops if the Notion token is missing on the production branch.
- **Scraping from GitHub servers:** tested 22 Dec 2026; all 8 sources worked. A site could still start blocking later.
