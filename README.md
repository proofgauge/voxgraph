# voxgraph

![voxgraph proof sheet](docs/proof-sheet.png)

![voxgraph bar-race demo](docs/demo.gif)

Studio-grade historical data and documentary infographic video engine. `voxgraph` turns CSV, YAML, JSON, or built-in historical presets into bar-chart races, animated timeline curves, and pictogram unit comparisons — then exports H.264 MP4, GIF, PNG frames, SRT captions, and an interactive HTML scrubber.

CPU-only. Python 3.11+. FFmpeg on `PATH` for MP4 and GIF.

## Install

```bash
pip install .
```

System packages: Python 3.11+, FFmpeg with `libx264`, and a serif/sans family such as Noto or Liberation.

## Quick start

```bash
voxgraph --preset empires-area --mode bar-race --theme vox-editorial --aspect 16:9 --output empires.mp4
voxgraph --preset world-cities --mode line-race --theme dark-doc --export-srt --output cities.mp4
voxgraph --preset fleet-strength --mode pictogram --theme newspaper-print --output fleet.png --year 1944
voxgraph preview-html --preset empires-area --mode bar-race --output empires.html
voxgraph studio --host 127.0.0.1 --port 8773 --no-open
```

## Presets

| ID | Subject | Span |
| --- | --- | --- |
| `empires-area` | Historical empire land area | 1–1991 |
| `world-cities` | Largest cities | 1500–2025 |
| `fleet-strength` | Great-power naval comparison | 1880–1945 |

Figures are rounded documentary reconstructions for teaching and motion graphics, not a scholarly census.

Custom data: `--data series.csv`, `--data series.yaml`, or `--data series.json`. CSV may be long (`year,entity,value`) or wide (`year,Series A,Series B`).

## Modes

- `bar-race` — interpolated ranking bars, overtake easing, leader delta badge, era annotation
- `line-race` — animated historical curves with milestone callouts
- `pictogram` — iconic unit-grid scale comparison

## Themes

`vox-editorial` · `parchment-atlas` · `newspaper-print` · `dark-doc`

## CLI

```text
voxgraph [--preset ID] [--data PATH] [--mode MODE] [--theme THEME]
         [--aspect 16:9|9:16] [--top-n N] [--fps N] [--duration SEC]
         [--font-scale F] [--grain 0-1] [--audio PATH] [--export-srt]
         [--output PATH] [--frames-dir DIR] [--config FILE]
voxgraph preview-html [same render flags] --output preview.html
voxgraph studio [--host 127.0.0.1] [--port 8773] [--no-open]
voxgraph presets
voxgraph themes
```

`--output` chooses the container: `.mp4` (H.264, `yuv420p`), `.gif` (FFmpeg palettegen/paletteuse), or `.png` still. `--frames-dir` writes the PNG sequence. `--config` loads YAML/JSON defaults; CLI flags override the file.

Example config: [`examples/config.yaml`](examples/config.yaml).

## Studio

`voxgraph studio` serves a dark-mode single-page desk from the Python standard library (`ThreadingHTTPServer`). Defaults: `127.0.0.1:8773`.

- `GET /` — preset, mode, theme, year scrubber, top-n, font-scale, grain
- `POST /api/preview` — PNG frame for the current controls
- Copy CLI Command — reproduces the current desk as a `voxgraph` invocation

## Library

```python
from voxgraph import load_preset, render_still
from voxgraph.options import RenderOptions

image = render_still(RenderOptions(preset="empires-area", mode="bar-race"), year=1920)
image.save("1920.png")
```

## Development

```bash
pip install -e ".[dev]"
ruff check src tests scripts
pytest
python scripts/build_visuals.py
```

## License

MIT © proofgauge

## Replacing an existing export

For PNG, GIF and MP4 output, choose a regular file in a writable directory with enough room for a new copy. The exporter prepares the replacement beside the destination. It only replaces the previous file after a successful write and a nonempty result. Symlinks and directory destinations are rejected for these file outputs. A nonempty file can still contain invalid media.

Temporary silent videos live inside the staging directory. An unrelated sibling with a .silent.mp4 suffix can coexist with the output. External subtitle and frame files are separate.

Covered entry points include `encode_mp4`, `encode_gif`, `save_png`. Run `python -m pytest -q tests/test_output_commit.py` to exercise interrupted and successful writes.

## Reusing frame directories

Use a separate folder for each cut. MP4 and GIF export check that the numbered
PNGs start at `frame_00000.png`, have no gaps and use one frame size.
The last numbered frame defines the end of the sequence.
When you request both a movie and a PNG folder, VoxGraph renders once.
The encoder consumes those exact frames. The standalone encode functions
only receive an image directory and cannot infer the intended data set.
For MP4, a short audio track is padded with silence. The video controls the
duration and the first audio stream is used even if the audio file has cover art.

Starting with this version, keep `.voxgraph-frames.json` with the sequence.
It records checksums for the numbered PNGs. Replacing a frame with an
unrelated image of the same size or losing the last frame stops export.
Older and hand-made folders without the manifest retain structural checks only.

A render stages the full PNG sequence before publishing it. Allow space for
the previous and new sequences. A shorter cut needs a fresh directory so no
existing frames are silently deleted. A normal failure restores earlier files.
During the final file-by-file update, avoid other readers and writers.
If a power loss leaves `.voxgraph-writing`, preserve its `previous` subfolder
for recovery and render again in an empty directory.

### Checking Studio menus

To test the native menu colors, form labels and preview at eight window widths,
start Studio on loopback and pass its printed URL to the test. Run this from
the repository root with Node.js, Playwright and its Chromium browser installed
for testing.

```sh
node tests/check-studio.cjs http://127.0.0.1:8000/
```

Set `STUDIO_BROWSER` to `webkit` or `firefox` to use that Playwright browser.
