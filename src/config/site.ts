export const SITE_NAME = 'João Pedro Lepecki';
export const SITE_TAGLINE = 'Proudly a maker.';

export const LINKEDIN_URL = 'https://www.linkedin.com/in/joao-pedro-lepecki-310464271/';
export const GITHUB_URL = 'https://github.com/JplepeckiBR';

export const X_URL = 'https://x.com/PekiMakes';
export const CONTACT_EMAIL = 'jpl@jplepecki.tech';
export const EMAIL_URL = `mailto:${CONTACT_EMAIL}`;

// The portrait sticker on the lab notebook links to the post that explains how it was made.
export const PORTRAIT_POST_HREF = '/posts/how-a-photo-becomes-a-riso-print';
export const PORTRAIT_REPO_URL = 'https://github.com/JplepeckiBR/portrait-filters';

// Shown on the left page of the open lab notebook. JP: rewrite in your own words.
// The "Right now" line under it is built from the current lab loop in Notion, not from here.
export const PROFILE_BIO = [
  'Brazilian maker based in Boston. I build at the edge of embedded hardware and data, and I write up everything I learn along the way.',
];

// Recurring Notion Calendar scheduling link (conflicts with JP's calendars are blocked automatically).
const DEFAULT_CAL_URL = 'https://calendar.notion.com/meet/joaolepecki/qb673yrq';

function validatedHttpsUrl(value: unknown): string | undefined {
  if (typeof value !== 'string' || value.trim() === '') return undefined;

  try {
    const url = new URL(value.trim());
    if (url.protocol !== 'https:' || !url.hostname) return undefined;
    return url.toString();
  } catch {
    return undefined;
  }
}

// If this link ever changes, change it in tools/functions/api/call.js too: that is where the
// /call form sends people after saving their answers.
export const CAL_URL = validatedHttpsUrl(import.meta.env.CAL_URL) ?? DEFAULT_CAL_URL;

export const CALL_FORM_URL = 'https://tools.jplepecki.tech/api/call';

// The "What's the call about?" menu on /call. Edit freely: the server stores whatever was chosen.
export const CALL_PURPOSES = [
  'Just a chat',
  'Work on a project together',
  'Internship or job',
  'Mentorship',
  'Startup or investment',
  'Question about a project or post',
  'Something else',
];

export type SocialIcon = 'linkedin' | 'x' | 'github' | 'email';

export const SOCIAL_LINKS: ReadonlyArray<{ label: string; href: string; icon: SocialIcon }> = [
  { label: 'LinkedIn', href: LINKEDIN_URL, icon: 'linkedin' },
  { label: 'X', href: X_URL, icon: 'x' },
  { label: 'GitHub', href: GITHUB_URL, icon: 'github' },
  { label: `Email ${CONTACT_EMAIL}`, href: EMAIL_URL, icon: 'email' },
];
