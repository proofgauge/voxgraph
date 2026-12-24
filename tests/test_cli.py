from __future__ import annotations

from pathlib import Path

from tests.conftest import EXAMPLES

from voxgraph.cli import main
from voxgraph.config import load_config, merge_config
from voxgraph.options import RenderOptions, cli_command


def test_cli_presets_themes_and_version(capsys) -> None:
    assert main(["presets"]) == 0
    out = capsys.readouterr().out
    assert "empires-area" in out
    assert main(["themes"]) == 0
    assert "dark-doc" in capsys.readouterr().out
    try:
        main(["--version"])
    except SystemExit as exc:
        assert exc.code == 0


def test_cli_preview_html_and_still(tmp_path: Path) -> None:
    html = tmp_path / "scrub.html"
    assert (
        main(
            [
                "preview-html",
                "--preset",
                "world-cities",
                "--mode",
                "line-race",
                "--theme",
                "dark-doc",
                "--output",
                str(html),
            ]
        )
        == 0
    )
    assert html.exists()
    still = tmp_path / "frame.png"
    assert (
        main(
            [
                "--preset",
                "fleet-strength",
                "--mode",
                "pictogram",
                "--theme",
                "newspaper-print",
                "--year",
                "1944",
                "--width",
                "480",
                "--height",
                "270",
                "--grain",
                "0.05",
                "--output",
                str(still),
            ]
        )
        == 0
    )
    assert still.read_bytes().startswith(b"\x89PNG")


def test_cli_custom_data(tmp_path: Path) -> None:
    out = tmp_path / "custom.png"
    assert (
        main(
            [
                "--data",
                str(EXAMPLES / "sample.json"),
                "--mode",
                "bar-race",
                "--width",
                "400",
                "--height",
                "225",
                "--output",
                str(out),
            ]
        )
        == 0
    )
    assert out.exists()


def test_config_merge_and_cli_command() -> None:
    payload = load_config(EXAMPLES / "config.yaml")
    options = merge_config(RenderOptions(), payload)
    assert options.preset == "empires-area"
    assert options.export_srt is True
    command = cli_command(options)
    assert "--preset empires-area" in command
    assert "--export-srt" in command


def test_cli_error_on_bad_preset() -> None:
    try:
        code = main(["--preset", "nope", "--output", "x.png"])
    except SystemExit as exc:
        code = exc.code
    assert code == 2
