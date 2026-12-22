// On Cloudflare Pages, a production build without the Notion token would publish sample content.
if (process.env.CF_PAGES && process.env.CF_PAGES_BRANCH === 'main' && !process.env.NOTION_TOKEN?.trim()) {
  console.error('NOTION_TOKEN is not set. Production would publish fixture sample content, so the build stops here.');
  process.exit(1);
}
