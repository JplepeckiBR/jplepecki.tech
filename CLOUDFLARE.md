# Moving jplepecki.tech to Cloudflare Pages

The order matters: GitHub Pages keeps serving the site until the last steps, so there is no downtime.

The main site deploys to the Pages project `jplepecki-site` by Direct Upload: the `deploy-cloudflare`
job in `.github/workflows/deploy.yml` uploads the same build GitHub Pages gets, on every push to `main`
and hourly. Cloudflare cannot connect this repo through Git because the `jp-tools` project already
uses it. Leave `jp-tools` (tools.jplepecki.tech) alone.

**pages.dev address:** https://jplepecki-site.pages.dev

Steps 1 to 4 were completed on 23 Dec 2026.

1. Create a Cloudflare API token with the permission Cloudflare Pages: Edit.
2. Save it as the GitHub secret `CLOUDFLARE_API_TOKEN` (`CLOUDFLARE_ACCOUNT_ID` is already set).
3. Run the "Deploy to GitHub Pages" workflow (or push to `main`).
4. Check the `*.pages.dev` address shows the real site.
5. Add `jplepecki.tech` as a site in Cloudflare (free plan). Before changing nameservers, confirm these exist:
   - MX `10 mx1.titan.email`, MX `20 mx2.titan.email`
   - TXT `v=spf1 include:spf.titan.email ~all`
   - TXT `titan1._domainkey` (the email signing key: copy the whole value)
   - any other record shown in the .tech Domains DNS panel
6. At .tech Domains, set the nameservers to the two Cloudflare gives you.
7. In the Pages project > Custom domains, add `jplepecki.tech` and `www.jplepecki.tech`.
8. Once the site loads from Cloudflare and email still arrives: remove the `deploy` job and the
   "Upload Pages artifact" step from `.github/workflows/deploy.yml` (keep the rest, it deploys
   Cloudflare), and turn off GitHub Pages in the repo settings.
