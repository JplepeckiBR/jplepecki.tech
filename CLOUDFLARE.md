# Moving jplepecki.tech to Cloudflare Pages

The order matters: GitHub Pages keeps serving the site until the last steps, so there is no downtime.

1. Cloudflare dashboard > Workers & Pages > Create > Pages > Connect to Git > `JplepeckiBR/jplepecki.tech`.
   Production branch `main`, build command `npm run build`, output directory `dist`.
2. In that project, add the same values the GitHub workflow uses, as environment variables:
   `NOTION_TOKEN` (secret), `NOTION_DS_STUDIES`, `NOTION_DS_LOOPS`, `NOTION_DS_DAILY_TARGETS`,
   `NOTION_DS_PROJECTS`, `NOTION_DS_CONTENT`, `NOTION_DS_WORK`, `NOTION_PAGE_README`, `CAL_URL`.
3. Check the `*.pages.dev` address shows the real site.
4. Settings > Builds > Deploy hooks: create one for `main`. Save its URL as the GitHub secret `CF_DEPLOY_HOOK`.
5. Add `jplepecki.tech` as a site in Cloudflare (free plan). Before changing nameservers, confirm these exist:
   - MX `10 mx1.titan.email`, MX `20 mx2.titan.email`
   - TXT `v=spf1 include:spf.titan.email ~all`
   - TXT `titan1._domainkey` (the email signing key: copy the whole value)
   - any other record shown in the .tech Domains DNS panel
6. At .tech Domains, set the nameservers to the two Cloudflare gives you.
7. In the Pages project > Custom domains, add `jplepecki.tech` and `www.jplepecki.tech`.
8. Once the site loads from Cloudflare and email still arrives: delete `.github/workflows/deploy.yml`
   and turn off GitHub Pages in the repo settings.
