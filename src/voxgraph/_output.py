"""Keep the previous export readable until its replacement is ready."""

from collections.abc import Iterator
from contextlib import contextmanager
from itertools import chain
from pathlib import Path
from tempfile import TemporaryDirectory

from voxgraph._sequence import MANIFEST, WRITING, ExportError
from voxgraph.options import RenderOptions


@contextmanager
def staged_output(destination: Path) -> Iterator[Path]:
    """Preserve the extension for encoders and keep rename on one filesystem."""
    destination.parent.mkdir(exist_ok=True, parents=True)
    if destination.is_symlink() or (destination.exists() and not destination.is_file()):
        raise ValueError(f"Choose a regular output file: {destination}")
    with TemporaryDirectory(prefix=".voxgraph-", dir=destination.parent) as directory:
        staged = Path(directory) / destination.name
        yield staged
        if not staged.is_file() or not staged.stat().st_size:
            raise RuntimeError(f"No data produced for {destination.name}")
        if destination.is_file():
            staged.chmod(destination.stat().st_mode & 0o777)
        staged.replace(destination)


def _identity(path: Path) -> tuple[int, int] | None:
    try:
        info = path.stat()
    except FileNotFoundError:
        return None
    return info.st_dev, info.st_ino


def check_paths(
    *outputs: Path,
    options: RenderOptions | None = None,
    audio: str | None = None,
    frames_dir: Path | None = None,
) -> None:
    """Reserve render inputs, sibling files and the numbered frame namespace."""
    inputs = [audio]
    if options:
        inputs.extend([options.data, options.config, options.audio])
    paths = {Path(value).resolve() for value in inputs if value}
    identities = {key for path in paths if (key := _identity(path)) is not None}
    for output in outputs:
        if output.is_symlink() or (output.exists() and not output.is_file()):
            raise ExportError(f"Choose a regular output file: {output}")
        path = output.resolve()
        key = _identity(path)
        if key in identities or any(
            path == other or path in other.parents or other in path.parents for other in paths
        ):
            raise ExportError(f"Choose distinct input and output files: {output}")
        paths.add(path)
        if key is not None:
            identities.add(key)

    if frames_dir is None:
        return
    folder = frames_dir.resolve()
    for path in paths:
        name = path.name.casefold()
        reserved = path.parent == folder and (
            name == MANIFEST or (name.startswith("frame_") and name.endswith(".png"))
        )
        if (
            reserved
            or path == folder
            or path in folder.parents
            or folder / WRITING in (path, *path.parents)
        ):
            raise ExportError(f"Choose a file outside the numbered frame sequence: {path}")
    if identities:
        for target in chain([folder / MANIFEST], folder.glob("frame_*.png")):
            if _identity(target) in identities:
                raise ExportError(f"Frame destination aliases another file: {target}")


def write_text_output(path: Path, text: str) -> Path:
    """Use the same complete-write boundary for HTML and subtitle text as for media."""
    with staged_output(path) as staged:
        if staged.write_text(text, encoding="utf-8") != len(text):
            raise OSError(f"Incomplete text output for {path}")
    return path


def gif_tick(index: int, fps: int) -> int:
    """Round an absolute frame boundary to FFmpeg's nearest centisecond."""
    if not 1 <= fps <= 100:
        raise ExportError("GIF frame rate must be between 1 and 100 fps")
    return int((index * 200 + fps) // (2 * fps))
