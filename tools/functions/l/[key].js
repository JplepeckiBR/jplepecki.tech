// The secret link. A wrong key gets the same 404 as any other missing page, so
// nobody can tell the difference between "wrong link" and "nothing here".
import { safeEqual, notFound, getConfig } from '../../lib/core.js';

export async function onRequestGet({ request, env, params }) {
  let cfg;
  try {
    cfg = await getConfig(env);
  } catch {
    return notFound();
  }
  if (!(await safeEqual(params.key, cfg.secretPath))) return notFound();
  let page = await env.ASSETS.fetch(new URL('/her/page.html', request.url));
  // Pages may answer with a redirect to the extensionless URL; follow it once.
  if (page.status >= 300 && page.status < 400 && page.headers.get('location')) {
    page = await env.ASSETS.fetch(new URL(page.headers.get('location'), request.url));
  }
  const res = new Response(page.body, page);
  res.headers.set('cache-control', 'no-store');
  res.headers.set('x-robots-tag', 'noindex, nofollow, noarchive');
  res.headers.set('referrer-policy', 'no-referrer');
  // The site-wide rule in public/_headers turns location off. Her page needs it for the
  // "share my precise location" box; the phone still asks her before giving anything.
  res.headers.set('permissions-policy', 'camera=(), microphone=(), geolocation=(self)');
  return res;
}
