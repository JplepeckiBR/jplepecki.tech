# Handwriting on the mat

Every note on the home page mat is one entry in `src/content/site/notes.json`.

To replace a typed note with your own handwriting: export the scribble from the reMarkable as SVG,
name it after the note's `id` (for example `resistor-check.svg`) and put it in this folder. The site
uses the file when it exists and the typed `text` when it does not.

To add a new scribble: add an entry to `src/content/site/notes.json` (`x` and `y` are percentages of the mat, `width`
is in pixels, rotation stays within 3 degrees) and drop the matching SVG here. An entry with no
`text` and no SVG is not drawn.

Export tips: white or light strokes read best on the green mat; keep the canvas cropped to the ink.
