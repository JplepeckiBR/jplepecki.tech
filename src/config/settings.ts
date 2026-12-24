import settings from '../content/site/settings.json';
import notes from '../content/site/notes.json';

/** One switch: while true, nothing on the site mentions lab loops. Edit in /admin (Site settings). */
export const LOOPS_PAUSED = settings.loopsPaused === true;
/** Slug of the project shown as "right now" in the notebook. Empty = none. */
export const NOW_PROJECT = typeof settings.nowProject === 'string' ? settings.nowProject.trim() : '';
export const BIO_LINES = String(settings.bio ?? '').split(/\n+/).map((line) => line.trim()).filter(Boolean);
export const MAT_NOTES = (Array.isArray(notes.notes) ? notes.notes : []) as Array<{ id: string; text?: string; x: number; y: number; rotation?: number; width?: number }>;
