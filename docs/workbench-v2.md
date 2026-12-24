# Workbench v2 (24 Dec 2026)

Branch `redesign/workbench-v2`. Rollback point for the live site: branch `backup/2026-12-24-live`.

| Desktop | Lamp off |
|---|---|
| ![Home](../review/workbench-v2/home--1440.png) | ![Lamp off](../review/workbench-v2/lamp-off--1440.png) |

![Phone](../review/workbench-v2/phone.png)

## The idea

A real bench seen from above. Everything on it is something JP made. The bench fills up as he builds.

| Piece | What it does |
|---|---|
| Mat | The hand-drawn projects, the board (navigation), the notebook (posts), the call pad |
| Lamp | Follows the pointer; shadows lean away from it. "Lamp off" leaves only LEDs, the meter and the pencil notes glowing |
| Parts tray | One bin per project. Empty numbered bins are the projects not built yet |
| Punch card | One column per week, a hole when something was published |
| Phone | The mat as one long strip that scrolls under the lamp, objects settling as they arrive, navigation as the gold fingers of a board edge |
| Label tape | `.dymo`: the one label style |

## One change, every view

```
Notion (Projects, posts)  ─┐
/admin (posts, projects,   ├─▶ loader ─▶ one project list ─▶ mat · tray · phone strip · tidy list
        settings, notes)  ─┘                              ─▶ projects page · project pages · board · sitemap
```

- A project appears everywhere when it is marked "On site" (Notion) or "Show on the site" (/admin).
- Status `Paused` greys the object and says "paused" on the mat, tray, phone and projects page.
- **Lab loops paused** (Site settings): the loader drops every loop, daily target and loop link, so the
  battery, the loop page, the nav link, the daily checklist and the sitemap entry all disappear together.
  Switch it off and they come back.
- A project with no drawing shows as a paper tag in the tray. To give it a place on the mat: add a
  drawing in `ProjectSpecimen.astro`, a line in `project-art.ts`, a slot in `home-desk.json`.

## /admin

Sveltia CMS, a static page. It signs in to GitHub and saves each change as a commit to `main`; the
site rebuilds in about two minutes. Nothing is stored on a server of ours.

| There | Is |
|---|---|
| Posts | Markdown in `src/content/posts/`. Draft stays off the site. Pictures go to `src/assets/uploads/` |
| Projects | JSON in `src/content/projects/`. A filled field wins over Notion |
| Site settings | Lab loops paused, "right now" project, the about text |
| Pencil notes | The notes on the mat (`src/content/site/notes.json`) |

Posts support headings, lists, quotes, code, tables, pictures (one alone, or several in a row as a
group) and a YouTube link alone on a line. Raw HTML is ignored.

## Still to do

- Handwriting: export from the reMarkable as SVG, name it after the note id, put it in `src/assets/notes/`.
- Drawings for future projects (each new one is a tag until drawn).
- Cut-out photos of the real objects, once there are photos.
