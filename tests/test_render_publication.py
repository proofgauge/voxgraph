"""Check input protection, related outputs and rollback with synthetic chart data."""

import json
from pathlib import Path

import pytest

from voxgraph import export, srt
from voxgraph._sequence import MANIFEST, WRITING, ExportError
from voxgraph.cli import main
from voxgraph.data import load_dataset
from voxgraph.html_preview import write_preview_html
from voxgraph.options import RenderOptions


@pytest.fixture
def settings(tmp_path):
    source = tmp_path / "points.json"
    data = {"title": "Fields", "series": {"Arcs": {"0": 10, "100": 40}}}
    source.write_text(json.dumps(data), encoding="utf-8")
    return RenderOptions(
        data=str(source),
        preset=None,
        output=str(tmp_path / "result.html"),
        width=320,
        height=180,
        grain=0,
        fps=10,
        duration=0.2,
    )


def _snapshot(directory):
    return {f.relative_to(directory): f.read_bytes() for f in directory.rglob("*") if f.is_file()}


@pytest.mark.parametrize("kind", ["data", "config"])
def test_html_command_cannot_replace_input(tmp_path, settings, kind):
    config = tmp_path / "settings.json"
    config.write_text(json.dumps(settings.to_dict()), encoding="utf-8")
    output = settings.data if kind == "data" else str(config)
    before = _snapshot(tmp_path)
    assert main(["preview-html", "--config", str(config), "-o", output]) == 2
    assert _snapshot(tmp_path) == before


@pytest.mark.parametrize("target", ["main", "srt"])
@pytest.mark.parametrize("link", ["hard", "symbolic"])
def test_destination_aliases_are_rejected_before_render(tmp_path, settings, target, link):
    output = Path(settings.output)
    caption = output.with_suffix(".srt")
    alias = output if target == "main" else caption
    if alias != output:
        output.write_text("previous", encoding="utf-8")
    try:
        if link == "hard":
            alias.hardlink_to(settings.data)
        else:
            alias.symlink_to(settings.data)
    except OSError:
        pytest.skip("Link type unsupported on this volume")
    before = _snapshot(tmp_path)
    options = settings.copy(export_srt=True, frames_dir=str(tmp_path / "frames"))
    with pytest.raises(ExportError):
        export.export_render(options)
    assert alias.samefile(settings.data)
    assert _snapshot(tmp_path) == before
    assert not (tmp_path / "frames").exists()


def test_direct_api_checks_data_config_and_audio(tmp_path, settings):
    source = Path(settings.data)
    dataset = load_dataset(source)
    config = tmp_path / "plan.png"
    config.write_bytes(b"prior configuration")
    audio = tmp_path / "clip.mp4"
    audio.write_bytes(b"prior input")
    before = _snapshot(tmp_path)
    with pytest.raises(ExportError, match="distinct"):
        write_preview_html(settings, source, dataset)
    with pytest.raises(ExportError, match="distinct"):
        srt.write_srt(source, dataset, settings)
    with pytest.raises(ExportError, match="distinct"):
        export.export_still(settings.copy(config=str(config)), config, dataset)
    with pytest.raises(ExportError, match="distinct"):
        export.encode_mp4(tmp_path, audio, 10, audio=str(audio))
    assert _snapshot(tmp_path) == before


def test_manifest_cannot_replace_the_dataset_or_config(tmp_path, settings):
    frames = tmp_path / "frames"
    frames.mkdir()
    original = Path(settings.data)
    source = frames / MANIFEST
    source.write_bytes(original.read_bytes())
    before = _snapshot(tmp_path)
    with pytest.raises(ExportError, match="outside"):
        export.write_frames(settings.copy(data=str(source)), frames)
    with pytest.raises(ExportError, match="outside"):
        export.export_render(settings.copy(config=str(source), frames_dir=str(frames)))
    assert _snapshot(tmp_path) == before


@pytest.mark.parametrize("command", ["preview-html", "render"])
def test_still_and_preview_honor_extra_outputs(tmp_path, settings, command):
    frames = tmp_path / "frames"
    suffix = ".png" if command == "render" else ".html"
    output = tmp_path / ("image" + suffix)
    assert (
        main(
            [
                command,
                "--data",
                settings.data,
                "-o",
                str(output),
                "--frames-dir",
                str(frames),
                "--width",
                "320",
                "--height",
                "180",
                "--grain",
                "0",
                "--duration",
                "0.1",
                "--fps",
                "30",
                "--export-srt",
            ]
        )
        == 0
    )
    assert output.stat().st_size > 100
    assert output.with_suffix(".srt").read_text(encoding="utf-8").count("-->") == 3
    assert len(list(frames.glob("frame_*.png"))) == 3
    assert (frames / MANIFEST).is_file()
    assert not (frames / WRITING).exists()


def test_short_html_write_leaves_original_intact(settings, monkeypatch):
    out = Path(settings.output)
    out.write_bytes(b"original")
    write = Path.write_text

    def short(file, text, **kwargs):
        return write(file, text[:24], **kwargs)

    monkeypatch.setattr(Path, "write_text", short)
    with pytest.raises(OSError, match="Incomplete"):
        write_preview_html(settings, out)
    assert out.read_bytes() == b"original"


def test_interrupted_subtitle_stream_leaves_original_intact(settings, monkeypatch):
    out = Path(settings.output).with_suffix(".srt")
    out.write_bytes(b"original")

    def interrupted(*args):
        yield "1\n00:00:00,000 --> 00:00:01,000\nFirst\n"
        raise KeyboardInterrupt

    monkeypatch.setattr(srt, "_blocks", interrupted)
    with pytest.raises(KeyboardInterrupt):
        srt.write_srt(out, load_dataset(settings.data), settings)
    assert out.read_bytes() == b"original"


@pytest.mark.parametrize("failure", ["encoder", "receipt", "caption", "interrupt"])
def test_failed_bundle_keeps_previous_movie_frames_and_subtitles(
    tmp_path,
    settings,
    monkeypatch,
    failure,
):
    movie = tmp_path / "chart.mp4"
    frames = tmp_path / "frames"
    frames.mkdir()
    for file in (movie, movie.with_suffix(".srt"), frames / "frame_00000.png", frames / MANIFEST):
        file.write_bytes(b"previous " + file.name.encode())
    before = _snapshot(tmp_path)
    replace = Path.replace
    write = Path.write_text

    def encode(folder, path, fps, audio=None):
        assert len(list(folder.glob("frame_*.png"))) == 2
        path.write_bytes(b"rendered movie")
        if failure == "encoder":
            raise OSError("Encoder stopped")

    def write_receipt(file, text, **kwargs):
        if failure == "receipt" and file.name == MANIFEST:
            return write(file, text[:16], **kwargs)
        return write(file, text, **kwargs)

    def publish(source, target):
        if target == movie.with_suffix(".srt") and source.parent.name != "previous":
            assert movie.read_bytes() == b"rendered movie"
            if failure == "caption":
                raise PermissionError("Caption locked")
            if failure == "interrupt":
                replace(source, target)
                raise KeyboardInterrupt
        return replace(source, target)

    monkeypatch.setattr(export, "encode_mp4", encode)
    monkeypatch.setattr(Path, "write_text", write_receipt)
    monkeypatch.setattr(Path, "replace", publish)
    plan = settings.copy(output=str(movie), export_srt=True, frames_dir=str(frames))
    with pytest.raises((KeyboardInterrupt, OSError, ExportError)):
        export.export_render(plan)
    assert _snapshot(tmp_path) == before
    assert not list(tmp_path.glob(".voxgraph-*"))
    assert not (frames / WRITING).exists()


@pytest.mark.parametrize("name", ["chart.png", "chart.srt", "frames/frame_00000.png"])
def test_newer_file_is_preserved_if_an_edit_arrives_while_rendering(
    tmp_path,
    settings,
    monkeypatch,
    name,
):
    destination = tmp_path / name
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(b"previous")
    options = settings.copy(
        output=str(tmp_path / "chart.png"),
        export_srt=True,
        frames_dir=str(tmp_path / "frames"),
    )
    expected = _snapshot(tmp_path)
    edited = b"edited during rendering"
    expected[Path(name)] = edited
    generate = export.render_sequence

    def edit_file(*args, **kwargs):
        destination.write_bytes(edited)
        yield from generate(*args, **kwargs)

    monkeypatch.setattr(export, "render_sequence", edit_file)
    with pytest.raises(ExportError, match="changed"):
        export.export_render(options)
    assert _snapshot(tmp_path) == expected


def test_locked_recovery_copy_is_kept_and_reported(tmp_path, settings, monkeypatch):
    out = Path(settings.output)
    out.write_bytes(b"approved")
    caption = out.with_suffix(".srt")
    replace = Path.replace

    def locked(source, target):
        if target == caption or (target == out and source.parent.name == "previous"):
            raise PermissionError("Locked")
        return replace(source, target)

    monkeypatch.setattr(Path, "replace", locked)
    with pytest.raises(ExportError, match="Could not restore") as error:
        export.export_render(settings.copy(export_srt=True))
    (recovery,) = tmp_path.glob(".voxgraph-*/previous/result.html")
    assert recovery.read_bytes() == b"approved"
    assert str(recovery) in str(error.value)


def test_config_cannot_become_its_own_html_output(tmp_path, settings, capsys):
    config = tmp_path / "plan.html"
    original = json.dumps({"data": settings.data}).encode()
    config.write_bytes(original)
    assert main(["preview-html", "--config", str(config), "-o", str(config)]) == 2
    assert "distinct" in capsys.readouterr().err
    assert config.read_bytes() == original
