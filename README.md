# Wallshelf

Sort a wallpaper folder by screen shape and resolution, in your browser. Nothing is uploaded or installed,
and originals are never changed.

**https://haloman363.github.io/wallshelf/**

Choose your folder, check the plan, then copy. Output goes to
`Wallshelf/<your folders>/<shape>/<resolution>/`. The site lists the exact rules.

- Any folder depth, including images at the top level
- Shapes: superwide, ultrawide, landscape, portrait
- Resolutions: 5K, 4K, 1440p, 1080p, 720p, small (judged on the short side)
- Safe to run again: identical files are skipped, name clashes are numbered, nothing is overwritten

Needs a desktop Chromium browser (Chrome, Edge; Brave with the File System Access API flag).

## Development

No build step, no dependencies.

    node test.mjs                        # sorting rules
    python3 -m http.server -d docs       # the site, at http://localhost:8000

`docs/` is published by GitHub Pages from `main`.

## History

Started as `image-sort.ps1`, a Windows-only PowerShell script (see the first commit).
Ideas for what comes next are in the [issues](https://github.com/Haloman363/wallshelf/issues).
