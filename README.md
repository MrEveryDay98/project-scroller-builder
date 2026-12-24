# Project Scroller builder

**[Open the page](https://mreveryday98.github.io/project-scroller-builder/)**

A page that turns your own NES copy of Zelda II into a Game Boy Color ROM, with the fan patch
[Zelda 2 Redux](https://github.com/ShadowOne333/Zelda2-Redux) applied. Drop the ROM on the page, build, save. It all happens in your
browser, and the ROM is never uploaded. You need an unmodified US copy of the game. The patch is downloaded from its authors' GitHub, or you can add it yourself.

There is no ROM, game art, music or patch file here. The game runs in emulators and on a real Game Boy Color.

- `index.html`: the page, one file with everything in it
- `source/`: what the page is made from. `python3 tools/make_page.py out.html` in that folder makes it again (needs Python and `py65`)

Free software under the GNU General Public License, version 3: see `LICENSE`. The page also contains Pyodide (Mozilla Public License 2.0)
and py65 (BSD license). An unofficial fan project, not connected with Nintendo.
