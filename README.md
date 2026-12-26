# Wallshelf

Sort a wallpaper folder by screen shape and resolution. Nothing is uploaded.

- **Web:** https://wallshelf.haloman.meme
- **Linux:** [Wallshelf-x86_64.AppImage](https://github.com/Haloman363/wallshelf/releases/latest/download/Wallshelf-x86_64.AppImage)
  (`chmod +x`, then run)

Choose your folder, check the plan, then copy. Output goes to `Wallshelf/<your folders>/<shape>/<resolution>/`.
The site lists the exact rules.

- Any folder depth; shapes from superwide to portrait; resolutions from 5K to under 720p
- Thumbnails for every folder in the plan
- Exact duplicates are skipped; look-alikes (resized or re-encoded copies) are listed for you to check
- Filter to the images that cover your screen
- Copy, or move: an original is deleted only after its copy is read back and matches
- Safe to run again: identical files are skipped, name clashes are numbered, nothing is overwritten

In Firefox and Safari the result is a ZIP (under 4 GB) and Move is not available.

## Development

    npm ci
    npm test          # sorting rules, duplicate grouping, ZIP writer
    npm start         # desktop app
    npm run dist      # AppImage in dist/

The website is `docs/` with no build step, published by GitHub Pages from `main`. The desktop app is the same
page in Electron. To release, set the version in `package.json` and push a `v*` tag.

## History

Started as `image-sort.ps1`, a Windows-only PowerShell script (see the first commit).
