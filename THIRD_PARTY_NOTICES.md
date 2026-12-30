# Third-party notices

AgentOS is licensed under the MIT License (see `LICENSE`). It bundles or
depends on the third-party components below.

## Bundled assets

### xterm.js 5.3.0 (MIT)

Files: `agentos/ui/assets/xterm.js`, `agentos/ui/assets/xterm-addon-fit.js`,
`agentos/ui/assets/xterm.css` — minified builds of
[xterm.js](https://github.com/xtermjs/xterm.js).

```
Copyright (c) 2017-2022, The xterm.js authors (https://github.com/xtermjs/xterm.js)
Copyright (c) 2014-2016, SourceLair Private Company (https://www.sourcelair.com)
Copyright (c) 2012-2013, Christopher Jeffrey (https://github.com/chjj/)

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in
all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
THE SOFTWARE.
```

### three.js r170 (MIT)

File: `agentos/ui/assets/three.module.min.js`, the unmodified minified module build of
[three.js](https://github.com/mrdoob/three.js) 0.170.0. Loaded by the World, the Office in 3D and the Stage.

Files: `agentos/ui/assets/three-addons/GLTFLoader.js` and `BufferGeometryUtils.js`, from the same
release's `examples/jsm`, under the same licence. Their one change is the import path: they import
`../three.module.min.js` (and each other) instead of the bare name `three`. Loaded by the Stage when
a scene holds a real model.

Models shown on the Stage are not shipped with Bento. They are downloaded on request from
[Poly Haven](https://polyhaven.com) (CC0) into the person's own home, each with its maker's name.

```
The MIT License

Copyright © 2010-2024 three.js authors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in
all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
THE SOFTWARE.
```

## Python dependencies

### certifi (MPL-2.0)

[certifi](https://github.com/certifi/python-certifi) is a required transitive
dependency of `httpx` and ships unmodified under the Mozilla Public License
2.0 (https://mozilla.org/MPL/2.0/). Its complete source code is available at
the repository above. AgentOS does not modify certifi; at runtime it prefers
the operating system's certificate store via `truststore`.

### Other dependencies (permissive)

All other Python dependencies, direct and transitive, are distributed under
permissive licenses:

| License | Packages |
|---|---|
| MIT / MIT-0 | fastapi, mcp, mcp-types, textual, truststore, pydantic, pydantic-core, rich, anyio, attrs, jsonschema, jsonschema-specifications, referencing, rpds-py, markdown-it-py, mdit-py-plugins, mdurl, linkify-it-py, uc-micro-py, h11, PyJWT, platformdirs, annotated-types, annotated-doc, typing-inspection, cffi |
| BSD (2/3-Clause) | uvicorn, httpx, httpcore, httpx2, httpcore2, httpx2-jsfetch, websockets, starlette, sse-starlette, click, idna, pycparser, Pygments |
| Apache-2.0 | python-multipart, opentelemetry-api, cryptography (Apache-2.0 OR BSD-3-Clause) |
| PSF-2.0 | typing_extensions |
| zlib | sqlcipher3, which bundles SQLCipher Community Edition (BSD-3-Clause, Zetetic LLC) and OpenSSL 3 (Apache-2.0). Not installed on 32-bit ARM, where no wheel exists. |

Each package's full license text is included in its `*.dist-info` directory
in the installed environment.
<!-- BEGIN GENERATED: apt dependencies (packaging/audit-licenses.sh) -->

## Debian/Ubuntu packages (agentos-desktop)

The `agentos-desktop` package depends on the components below. They are
installed from the distribution's own archive — AgentOS does not bundle,
modify or redistribute them. Generated by `packaging/audit-licenses.sh`.

| Package | Version | Licence | Role |
|---|---|---|---|
| sway | 1.10.1-2 | Expat | shipped (Depends) |
| xwayland | 2:24.1.6-1ubuntu1.1 | MIT/X11 (free-form) | shipped (Depends) |
| seatd | 0.9.1-1 | Expat | shipped (Depends) |
| swaylock | 1.8.2-1 | Expat | shipped (Depends) |
| swayidle | 1.8.0-1 | Expat | shipped (Depends) |
| swaybg | 1.2.1-1 | Expat | shipped (Depends) |
| grim | 1.4.0+ds-2build2 | Expat | shipped (Depends) |
| slurp | 1.5.0-1 | Expat | shipped (Depends) |
| xdg-desktop-portal-wlr | 0.7.1-2 | Expat | shipped (Depends) |
| pipewire | 1.4.7-3ubuntu2 | Expat | shipped (Depends) |
| wireplumber | 0.5.10-3ubuntu1 | MIT | shipped (Depends) |
| network-manager | 1.52.0-1ubuntu3.4 | GPL-2+ | interface only (D-Bus), not shipped |
| bluez | 5.83-1~exp1ubuntu0.1 | GPL-2+ | interface only (D-Bus), not shipped |
| upower | 1.90.9-5 | GPL-2+ | interface only (D-Bus), not shipped |
| xdg-desktop-portal | 1.20.3+ds-1ubuntu1.1 | LGPL-2.1+ | interface only (D-Bus), not shipped |

<!-- END GENERATED -->

## Bundled assets

| Asset | Version | Licence | Role |
|---|---|---|---|
| Inter (variable) — `agentos/ui/assets/InterVariable.woff2` | 4.x | SIL Open Font License 1.1 | the shell's UI typeface (© The Inter Project Authors, rsms.me/inter) |
| Fraunces (Latin, variable) — `agentos/ui/assets/stage/fonts/fraunces-latin-wght-normal.woff2` | 1.000 | SIL Open Font License 1.1 | headlines in a BIG answer (© 2020 The Fraunces Project Authors, github.com/undercasetype/Fraunces) |
| Newsreader (Latin, variable) — `agentos/ui/assets/stage/fonts/newsreader-latin-wght-normal.woff2` | 1.003 | SIL Open Font License 1.1 | headlines in a BIG answer (© 2020 The Newsreader Project Authors, github.com/productiontype/Newsreader) |
| Cormorant (Latin, 500) — `agentos/ui/assets/stage/fonts/cormorant-500.woff2` | 4.001 | SIL Open Font License 1.1 | headlines in a BIG answer (© 2015 The Cormorant Project Authors, github.com/CatharsisFonts/Cormorant) |
| Fraunces Italic (Latin, variable) — `agentos/ui/assets/reel/fonts/fraunces-latin-wght-italic.woff2` | 1.000 | SIL Open Font License 1.1 | the large words in a reel (© 2018 The Fraunces Project Authors) |
| Anton (Latin) — `agentos/ui/assets/reel/fonts/anton-latin-400-normal.woff2` | 2.x | SIL Open Font License 1.1 | the large words in a reel (© 2020 The Anton Project Authors, github.com/googlefonts/AntonFont) |
| Caveat Brush (Latin) — `agentos/ui/assets/reel/fonts/caveat-brush-latin-400-normal.woff2` | 1.x | SIL Open Font License 1.1 | handwriting in the Scrapbook reel (© 2015 Google Inc., github.com/googlefonts/caveat) |
| 105 photographed objects — `agentos/ui/assets/reel/props/*.webp` | — | CC0 1.0 | what a reel shows. Photographed from Poly Haven's scans (polyhaven.com) by `packaging/dev/reels/props.py`; which scan and who made it is in `props.json` |
| 110 instrument sounds — `agentos/ui/assets/reel/band.mp3`, `band.json` | 0.2 / 2023 | MIT, parts CC0 1.0 and public domain | the music under a reel. Notes from MuseScore_General (© 2018-2021 S. Christian Collins, from Fluid (R3) GM © 2000-2002, 2008 Frank Wen and Fluid Mono © 2014-2017 Michael Cowgill), drums and effects from Sonic Pi's CC0 samples, cut by `packaging/dev/reels/instruments.py`. The text is in `band-LICENSE.txt` beside them |

The Open Font License's text is beside them, in `agentos/ui/assets/stage/fonts/OFL.txt` and `agentos/ui/assets/reel/fonts/OFL.txt`.

A BIG answer may also show things fetched for it when it is made, never shipped with Bento, each credited on the
picture: map data © OpenStreetMap contributors (ODbL) through OpenFreeMap and OpenMapTiles, NASA photographs,
Wikimedia Commons photographs under their own free licences, and Poly Haven scans (CC0).

## Ported code

| Code | Licence | Role |
|---|---|---|
| doneitrightai (TrainForge) — `agentos/slm.py`, `agentos/slm_worker/worker.py` | MIT, Copyright (c) 2026 TrainForge contributors | Train: the LoRA fine-tuning recipe, Hub search, column detection, the job runner and the goal-to-model run were ported from it. Its licence text is the MIT text in `LICENSE`, with that copyright line. |

Train's own libraries are installed on request and are not distributed with Bento
(`agentos/components.py`, `train-stack`): PyTorch (BSD-3-Clause), transformers, peft,
accelerate, safetensors and sentencepiece (Apache-2.0). Base models are downloaded from the
Hugging Face Hub under their own licences, shown beside each in the Train app.

## Bundled data

| Data | Licence | Role |
|---|---|---|
| MITRE ATT&CK® (Enterprise matrix) — technique, tool and malware names in `agentos/ethics_library.json` | ATT&CK Terms of Use: royalty-free, for research, development and commercial use, keeping MITRE's copyright line and licence | most of the ethics library's phrases and every program name. "Enterprise" names the matrix for company networks, not a paid edition. |
| MITRE ATLAS™ — technique names in `agentos/ethics_library.json` | Apache-2.0 | the AI-attack phrases |
| MIT AI Risk Repository — category names only | CC BY 4.0 | how flags are sorted |

The full licence texts and attributions are in `agentos/ethics_library_NOTICE.md`, which ships beside the data.
