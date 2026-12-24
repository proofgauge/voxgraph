"""Command-line interface for voxgraph."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from voxgraph import __version__
from voxgraph.config import load_config, merge_config
from voxgraph.data import DatasetError
from voxgraph.export import ExportError, export_render, export_still
from voxgraph.html_preview import write_preview_html
from voxgraph.modes import MODES
from voxgraph.options import RenderOptions, cli_command, validate_options
from voxgraph.presets import PRESET_IDS, list_presets
from voxgraph.themes import THEME_IDS


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="voxgraph",
        description="Studio-grade historical data and documentary infographic video engine.",
    )
    parser.add_argument("--version", action="version", version=f"voxgraph {__version__}")
    sub = parser.add_subparsers(dest="command")

    render = sub.add_parser("render", help="Render MP4, GIF, stills, or PNG frames.")
    _add_render_flags(render)

    preview = sub.add_parser("preview-html", help="Write an interactive HTML chart scrubber.")
    _add_render_flags(preview)
    preview.set_defaults(output="voxgraph-preview.html")

    studio = sub.add_parser("studio", help="Launch the local dark-mode studio.")
    studio.add_argument("--host", default="127.0.0.1")
    studio.add_argument("--port", type=int, default=8773)
    studio.add_argument("--no-open", action="store_true", help="Do not open a browser.")

    presets = sub.add_parser("presets", help="List built-in historical datasets.")
    presets.add_argument("--json", action="store_true")

    sub.add_parser("themes", help="List visual themes.")
    return parser


def _add_render_flags(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--config", help="YAML or JSON config file.")
    parser.add_argument("--preset", choices=PRESET_IDS, help="Built-in historical dataset.")
    parser.add_argument("--data", help="CSV, YAML, or JSON dataset path.")
    parser.add_argument("--mode", choices=MODES, help="bar-race, line-race, or pictogram.")
    parser.add_argument("--theme", choices=THEME_IDS, help="Visual theme.")
    parser.add_argument("--aspect", choices=("16:9", "9:16"), help="Frame aspect ratio.")
    parser.add_argument("--top-n", type=int, dest="top_n")
    parser.add_argument("--fps", type=int)
    parser.add_argument("--duration", type=float)
    parser.add_argument("--font-scale", type=float, dest="font_scale")
    parser.add_argument("--grain", type=float)
    parser.add_argument("--audio", help="Optional soundtrack to mux into MP4.")
    parser.add_argument("--export-srt", action="store_true", dest="export_srt")
    parser.add_argument("--output", "-o", help="Output path (.mp4, .gif, .png, .html).")
    parser.add_argument("--frames-dir", dest="frames_dir", help="Also write PNG frames here.")
    parser.add_argument("--width", type=int)
    parser.add_argument("--height", type=int)
    parser.add_argument("--year", type=float, help="Year for still PNG export.")
    parser.add_argument("--title", help="Override dataset title.")


def _namespace_to_options(ns: argparse.Namespace) -> RenderOptions:
    options = RenderOptions()
    if getattr(ns, "config", None):
        options = merge_config(options, load_config(ns.config))
        options.config = ns.config
    mapping = {
        "preset": "preset",
        "data": "data",
        "mode": "mode",
        "theme": "theme",
        "aspect": "aspect",
        "top_n": "top_n",
        "fps": "fps",
        "duration": "duration",
        "font_scale": "font_scale",
        "grain": "grain",
        "audio": "audio",
        "output": "output",
        "frames_dir": "frames_dir",
        "width": "width",
        "height": "height",
        "year": "year",
        "title": "title",
    }
    for attr, field in mapping.items():
        value = getattr(ns, attr, None)
        if value is not None:
            setattr(options, field, value)
    if getattr(ns, "export_srt", False):
        options.export_srt = True
    if options.data:
        options.preset = options.preset if ns.preset else None
    return options


def _print_presets(as_json: bool) -> None:
    rows = list_presets()
    if as_json:
        import json

        print(json.dumps(rows, indent=2))
        return
    for row in rows:
        print(f"{row['id']:16}  {row['years']:11}  {row['title']} — {row['subtitle']}")


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    parser = build_parser()
    known_commands = {"render", "preview-html", "studio", "presets", "themes"}
    if argv and argv[0] not in known_commands and not argv[0].startswith("-"):
        parser.error(f"Unknown command '{argv[0]}'")
    help_flags = {"--version", "-h", "--help"}
    # Default to render so `voxgraph --preset empires-area` works.
    if not argv or (argv[0].startswith("-") and argv[0] not in help_flags):
        argv = ["render", *argv]
    ns = parser.parse_args(argv)
    try:
        if ns.command == "presets":
            _print_presets(ns.json)
            return 0
        if ns.command == "themes":
            for theme_id in THEME_IDS:
                print(theme_id)
            return 0
        if ns.command == "studio":
            from voxgraph.studio import serve_studio

            serve_studio(host=ns.host, port=ns.port, open_browser=not ns.no_open)
            return 0
        options = validate_options(_namespace_to_options(ns))
        if ns.command == "preview-html":
            if not options.output or options.output == "voxgraph.mp4":
                options.output = "voxgraph-preview.html"
            path = write_preview_html(options, options.output)
            print(path)
            return 0
        if options.output and Path(options.output).suffix.lower() == ".png":
            path = export_still(options, Path(options.output))
            print(path)
            return 0
        path = export_render(options)
        print(path)
        print(cli_command(options), file=sys.stderr)
        return 0
    except (DatasetError, ExportError, ValueError, KeyError, FileNotFoundError) as exc:
        print(f"voxgraph: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
