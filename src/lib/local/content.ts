// Content kept in this repo and edited from /admin: posts as Markdown, projects as small JSON files.
// It is converted to the same shapes the Notion loader produces, so every page treats both alike.
import { readdir, readFile } from 'node:fs/promises';
import path from 'node:path';
import { marked, type Token } from 'marked';
import { parse as parseYaml } from 'yaml';
import { tableOfContents } from '../notion/blocks';
import { localizeImage } from '../notion/images';
import type { ContentBlock, PostEntry, ProjectEntry, RichTextSpan, SerializedImage, SiteStatus } from '../notion/types';

interface Logger { info(message: string): void; warn(message: string): void }

const POSTS_DIR = path.resolve('src/content/posts');
const PROJECTS_DIR = path.resolve('src/content/projects');
const SLUG = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;
const NOTION_HOST = /notion\.so|notion\.site|notionusercontent|notion-static|prod-files-secure/i;

const text = (value: unknown): string | undefined => {
  const cleaned = typeof value === 'string' || typeof value === 'number' ? String(value).trim() : '';
  return cleaned || undefined;
};

async function files(directory: string, extension: string): Promise<string[]> {
  try {
    return (await readdir(directory)).filter((name) => name.endsWith(extension)).sort();
  } catch {
    return [];
  }
}

const slugify = (value: string) =>
  value.normalize('NFKD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');

async function image(source: string, alt: string, context: string): Promise<SerializedImage> {
  const reference = /^https:\/\//i.test(source) ? { url: source, alt } : { fixturePath: decodeURI(source), alt };
  return localizeImage(reference, context);
}

function safeHref(href: unknown): string | undefined {
  if (typeof href !== 'string' || NOTION_HOST.test(href)) return undefined;
  return /^(https?:\/\/|mailto:|\/|#)/i.test(href) ? href : undefined;
}

type Marks = Omit<RichTextSpan, 'text'>;

function spans(tokens: Token[] = [], marks: Marks = {}): RichTextSpan[] {
  const out: RichTextSpan[] = [];
  for (const token of tokens) {
    const inner = 'tokens' in token && Array.isArray(token.tokens) ? token.tokens : undefined;
    if (token.type === 'strong') out.push(...spans(inner, { ...marks, bold: true }));
    else if (token.type === 'em') out.push(...spans(inner, { ...marks, italic: true }));
    else if (token.type === 'del') out.push(...spans(inner, { ...marks, strikethrough: true }));
    else if (token.type === 'link') out.push(...spans(inner, { ...marks, href: safeHref(token.href) }));
    else if (token.type === 'codespan') out.push({ text: token.text, ...marks, code: true });
    else if (token.type === 'br') out.push({ text: '\n', ...marks });
    else if (token.type === 'image') out.push({ text: token.text, ...marks });
    else if (token.type === 'text' && inner) out.push(...spans(inner, marks));
    else if (token.type === 'text' || token.type === 'escape') out.push({ text: token.text, ...marks });
  }
  return out
    .filter((span) => span.text)
    .map((span) => Object.fromEntries(Object.entries(span).filter(([, value]) => value !== undefined)) as RichTextSpan);
}

function youtubeId(value: string): string | undefined {
  return /^https:\/\/(?:www\.)?(?:youtube\.com\/watch\?v=|youtu\.be\/)([A-Za-z0-9_-]{11})\S*$/.exec(value)?.[1];
}

async function markdownBlocks(markdown: string, slug: string, title: string): Promise<ContentBlock[]> {
  let count = 0;
  const anchors = new Set<string>();
  const id = () => `local-${slug}-${(count += 1)}`;

  const convert = async (tokens: Token[]): Promise<ContentBlock[]> => {
    const blocks: ContentBlock[] = [];
    for (const token of tokens) {
      if (token.type === 'heading') {
        const richText = spans(token.tokens);
        if (!richText.length) continue;
        let anchor = slugify(richText.map((span) => span.text).join('')) || `section-${count + 1}`;
        while (anchors.has(anchor)) anchor = `${anchor}-2`;
        anchors.add(anchor);
        blocks.push({ id: id(), type: token.depth <= 2 ? 'heading2' : 'heading3', richText, anchor });
      } else if (token.type === 'paragraph') {
        const inline = token.tokens ?? [];
        const pictures = inline.filter((part) => part.type === 'image');
        const words = inline.filter((part) => part.type !== 'image' && part.type !== 'br' && part.raw.trim());
        const video = youtubeId(token.raw.trim());
        if (pictures.length && !words.length) {
          const images: SerializedImage[] = [];
          for (const picture of pictures) {
            if (picture.type !== 'image') continue;
            images.push(await image(picture.href, text(picture.text) ?? `${title} image`, `post "${slug}" image ${picture.href}`));
          }
          blocks.push(images.length === 1 ? { id: id(), type: 'image', image: images[0] } : { id: id(), type: 'imageGroup', images });
        } else if (video) {
          blocks.push({ id: id(), type: 'youtube', videoId: video, title });
        } else {
          const richText = spans(inline);
          if (richText.length) blocks.push({ id: id(), type: 'paragraph', richText });
        }
      } else if (token.type === 'list') {
        const items = [];
        for (const item of token.items as Array<{ tokens: Token[] }>) {
          const own = item.tokens.filter((part) => part.type === 'text' || part.type === 'paragraph');
          const nested = item.tokens.filter((part) => part.type !== 'text' && part.type !== 'paragraph');
          items.push({ richText: spans(own.flatMap((part) => ('tokens' in part && part.tokens) || [])), children: await convert(nested) });
        }
        blocks.push({ id: id(), type: token.ordered ? 'numberedList' : 'bulletedList', items });
      } else if (token.type === 'blockquote') {
        const richText = spans((token.tokens ?? []).flatMap((part) => ('tokens' in part && part.tokens) || []));
        if (richText.length) blocks.push({ id: id(), type: 'quote', richText });
      } else if (token.type === 'hr') {
        blocks.push({ id: id(), type: 'divider' });
      } else if (token.type === 'code' && token.text) {
        blocks.push({ id: id(), type: 'code', code: token.text, language: text(token.lang) });
      } else if (token.type === 'table') {
        const cell = (value: { tokens: Token[] }) => spans(value.tokens).map((span) => span.text).join('');
        blocks.push({
          id: id(),
          type: 'table',
          caption: 'Table',
          columns: token.header.map((header: { tokens: Token[] }, index: number) => ({
            label: cell(header) || `Column ${index + 1}`,
            ...(token.align[index] ? { align: token.align[index] } : {}),
          })),
          rows: token.rows.map((row: Array<{ tokens: Token[] }>) => ({ cells: row.map(cell) })),
        });
      }
      // Raw HTML in a post is ignored on purpose.
    }
    return blocks;
  };

  return convert(marked.lexer(markdown));
}

export async function loadLocalPosts(projects: ProjectEntry[], includeDrafts: boolean, logger: Logger): Promise<PostEntry[]> {
  const posts: PostEntry[] = [];
  for (const name of await files(POSTS_DIR, '.md')) {
    const slug = name.replace(/\.md$/, '');
    const source = await readFile(path.join(POSTS_DIR, name), 'utf8');
    const match = /^---\r?\n([\s\S]*?)\r?\n---\r?\n?([\s\S]*)$/.exec(source);
    const meta = (match ? parseYaml(match[1]) : {}) as Record<string, unknown>;
    const title = text(meta?.title);
    const siteStatus = (['Draft', 'In progress', 'Published'] as const).find((status) => status === meta?.status) ?? 'Draft';
    if (siteStatus === 'Draft' && !includeDrafts) continue;
    // One bad file must not stop the hourly rebuild: it is skipped with a warning.
    if (!match || !title || !SLUG.test(slug)) {
      logger.warn(`Local post ${name} skipped: it needs a title and a file name in lower-case-with-dashes`);
      continue;
    }
    try {
      const blocks = await markdownBlocks(match[2], slug, title);
      const hero = text(meta.hero) ? await image(text(meta.hero)!, text(meta.heroAlt) ?? `${title} hero image`, `post "${slug}" hero`) : undefined;
      const project = projects.find((candidate) => candidate.slug === text(meta.project));
      const date = /^\d{4}-\d{2}-\d{2}/.exec(meta.date instanceof Date ? meta.date.toISOString() : String(meta.date ?? ''))?.[0];
      const post: PostEntry = {
        notionId: `local-post-${slug}`,
        title,
        slug,
        siteStatus: siteStatus as SiteStatus,
        inProgress: siteStatus === 'In progress',
        publishedDate: date,
        series: text(meta.series),
        part: typeof meta.part === 'number' && Number.isFinite(meta.part) ? meta.part : undefined,
        excerpt: text(meta.excerpt),
        hero,
        topics: [],
        projectIds: project ? [project.notionId] : [],
        workIds: [],
        loopIds: [],
        blocks,
        contents: tableOfContents(blocks),
        buildLog: [],
      };
      posts.push(JSON.parse(JSON.stringify(post)));
    } catch (error) {
      logger.warn(`Local post ${name} skipped: ${error instanceof Error ? error.message : String(error)}`);
    }
  }
  if (posts.length) logger.info(`Loaded ${posts.length} post(s) from src/content/posts`);
  return posts;
}

/** A project file wins over Notion for every field it fills in; a file with no Notion twin is a project of its own. */
export async function mergeLocalProjects(projects: ProjectEntry[], logger: Logger): Promise<ProjectEntry[]> {
  const merged = [...projects];
  for (const name of await files(PROJECTS_DIR, '.json')) {
    const slug = name.replace(/\.json$/, '');
    try {
      const local = JSON.parse(await readFile(path.join(PROJECTS_DIR, name), 'utf8')) as Record<string, unknown>;
      const cover = text(local.cover)
        ? await image(text(local.cover)!, text(local.coverAlt) ?? `${text(local.name) ?? slug} project cover`, `project "${slug}" cover`)
        : undefined;
      const fields = {
        name: text(local.name),
        status: text(local.status),
        whatItIs: text(local.whatItIs),
        nextAction: text(local.nextAction),
        cover,
        onSite: typeof local.onSite === 'boolean' ? local.onSite : undefined,
      };
      const filled = Object.fromEntries(Object.entries(fields).filter(([, value]) => value !== undefined));
      const index = merged.findIndex((project) => project.slug === slug);
      if (index >= 0) merged[index] = { ...merged[index], ...filled };
      else if (fields.name && SLUG.test(slug)) {
        merged.push({ notionId: `local-project-${slug}`, slug, name: fields.name, onSite: fields.onSite ?? true, loopIds: [], ...filled } as ProjectEntry);
      }
    } catch (error) {
      logger.warn(`Local project ${name} skipped: ${error instanceof Error ? error.message : String(error)}`);
    }
  }
  return merged;
}
