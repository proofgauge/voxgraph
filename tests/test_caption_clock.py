"""Compare actual frame boundaries, SRT clocks and silent audio with synthetic charts."""

import json
import shutil
import subprocess
import wave
from pathlib import Path

import pytest
from PIL import Image

from voxgraph.data import dataset_from_mapping
from voxgraph.export import ExportError, encode_gif, export_render
from voxgraph.options import RenderOptions
from voxgraph.srt import build_srt, write_srt


def _dataset():
    return dataset_from_mapping(
        {
            "title": "Arc counts",
            "series": {"Blue": {"0": 2, "100": 10}, "Green": {"0": 9, "100": 3}},
        }
    )


def _milliseconds(timestamp):
    hh, mm, ss = timestamp.split(":")
    seconds, ms = ss.split(",")
    return ((int(hh) * 60 + int(mm)) * 60 + int(seconds)) * 1000 + int(ms)


def _cues(text):
    cues = []
    for i, block in enumerate(text.strip().split("\n\n"), start=1):
        number, timing, label, summary = block.splitlines()
        assert number == str(i) and label and summary
        start, stop = (_milliseconds(t) for t in timing.split(" --> "))
        assert stop > start
        assert start == (cues[-1][1] if cues else 0)
        cues.append((start, stop))
    return cues


@pytest.mark.parametrize("fps", [24, 25, 30, 60, 120])
def test_burst_of_one_frame_cues_preserves_full_clock(tmp_path, fps):
    options = RenderOptions(fps=fps, duration=1)
    dataset = _dataset()
    text = build_srt(dataset, options)
    actual = _cues(text)
    assert actual[-1][1] == 1000
    if fps <= 100:
        assert len(actual) == fps
        assert [a for a, _ in actual] == [round(i / fps * 1000) for i in range(fps)]
    assert "Blue leads" in text and "Green leads" in text
    path = write_srt(tmp_path / "track.srt", dataset, options)
    assert path.read_text(encoding="utf-8") == text


@pytest.mark.parametrize(
    ("duration", "fps", "end_ms"),
    [
        (0.01, 24, 42),
        (0.26, 10, 300),
        (1.01, 30, 1000),
        (3601.0, 1, 3_601_000),
    ],
)
def test_end_is_based_on_emitted_frame_count(duration, fps, end_ms):
    text = build_srt(_dataset(), RenderOptions(duration=duration, fps=fps))
    assert _cues(text)[-1][1] == end_ms


def test_multiline_labels_cannot_split_a_cue():
    dataset = _dataset()
    dataset.title = "A" * 2500 + "\r\n\r\nFields"
    dataset.series[0].name = "Blue\n\nArcs"
    text = build_srt(dataset, RenderOptions(fps=30, duration=0.25))
    assert len(_cues(text)) == 8
    assert "Blue Arcs leads" in text


@pytest.mark.parametrize(
    "setting",
    [
        {"fps": 1001},
        {"fps": 29.97},
        {"duration": float("inf")},
        {"duration": float("nan")},
    ],
)
def test_bad_subtitle_clock_preserves_previous_file(tmp_path, setting):
    old = tmp_path / "result.srt"
    old.write_bytes(b"previous")
    with pytest.raises(ValueError):
        write_srt(old, _dataset(), RenderOptions(**setting))
    assert old.read_bytes() == b"previous"


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="FFmpeg required")
def test_gif_last_delay_and_caption_end_agree(tmp_path):
    folder = tmp_path / "frames"
    folder.mkdir()
    for index in range(2):
        image = Image.new("RGB", (320, 180), (index * 50, 33, 47))
        image.save(folder / f"frame_{index:05d}.png")
    target = tmp_path / "two.gif"
    clip = encode_gif(folder, target, 30)
    options = RenderOptions(duration=2 / 30, fps=30, output=str(clip))
    times = _cues(build_srt(_dataset(), options))
    with Image.open(clip) as gif:
        assert gif.n_frames == len(times) == 2
        for index, (start, end) in enumerate(times):
            gif.seek(index)
            assert gif.info["duration"] == end - start
    assert times == [(0, 30), (30, 70)]


def _silent_job(directory: Path) -> RenderOptions:
    dataset = directory / "points.json"
    dataset.write_text(json.dumps({"series": {"Arcs": {"0": 1, "100": 3}}}), encoding="utf-8")
    track = directory / "silence.wav"
    with wave.open(str(track), "wb") as wav:
        wav.setparams((2, 2, 48000, 2400, "NONE", ""))
        wav.writeframes(bytes(2400 * 4))
    return RenderOptions(
        data=str(dataset),
        output=str(directory / "clip.mp4"),
        audio=str(track),
        fps=30,
        duration=0.104,
        width=320,
        height=180,
        grain=0,
        export_srt=True,
        frames_dir=str(directory / "frames"),
    )


@pytest.mark.skipif(
    not shutil.which("ffmpeg") or not shutil.which("ffprobe"),
    reason="FFmpeg tools required",
)
def test_actual_silent_mp4_duration_matches_caption_end(tmp_path):
    settings = _silent_job(tmp_path)
    clip = export_render(settings)
    cues = _cues(clip.with_suffix(".srt").read_text(encoding="utf-8"))
    assert cues == [(0, 33), (33, 67), (67, 100)]
    meta = json.loads(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "stream=codec_type,duration,nb_frames",
                "-of",
                "json",
                str(clip),
            ],
            timeout=30,
        )
    )
    streams = {s["codec_type"]: s for s in meta["streams"]}
    assert int(streams["video"]["nb_frames"]) == 3
    for kind in ("video", "audio"):
        assert float(streams[kind]["duration"]) == pytest.approx(0.1, abs=0.002)
    pcm = subprocess.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            str(clip),
            "-map",
            "0:a:0",
            "-f",
            "s16le",
            "-",
        ],
        timeout=30,
    )
    assert len(pcm) >= 4800 * 4 and not any(pcm)


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="FFmpeg required")
def test_truncated_audio_cannot_replace_prior_exports(tmp_path):
    settings = _silent_job(tmp_path)
    audio = Path(settings.audio)
    audio.write_bytes(audio.read_bytes()[:-4800])
    previous = [tmp_path / "clip.mp4", tmp_path / "clip.srt"]
    for path in previous:
        path.write_bytes(b"previous")
    with pytest.raises(ExportError):
        export_render(settings)
    assert all(p.read_bytes() == b"previous" for p in previous)
    assert not list((tmp_path / "frames").iterdir())
