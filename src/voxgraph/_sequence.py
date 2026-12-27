"""Publish one numbered PNG sequence and check it before reusing it."""

from __future__ import annotations

import hashlib
import json
import shutil
import stat
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from tempfile import mkdtemp

MANIFEST = ".voxgraph-frames.json"
WRITING = ".voxgraph-writing"


class ExportError(RuntimeError):
    pass


def file_digest(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(128 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def frame_paths(directory: Path, count: int) -> list[Path]:
    return [directory / f"frame_{i:05d}.png" for i in range(count)]


def verify_receipt(directory: Path, paths: list[Path], project: str | None = None) -> None:
    """Hand-made frames without a receipt still undergo PNG and geometry checks."""
    if (directory / WRITING).exists():
        raise ExportError(f"Unfinished frame export in {directory}")
    manifest = directory / MANIFEST
    if not manifest.exists() and not manifest.is_symlink():
        return
    if manifest.is_symlink() or not manifest.is_file():
        raise ExportError(f"Expected a regular frame manifest at {manifest}")
    try:
        receipt = json.loads(manifest.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ExportError(f"Unreadable frame manifest at {manifest}") from exc
    if not isinstance(receipt, dict) or receipt.get("version") != 1:
        raise ExportError("Unknown frame manifest format. Regenerate the sequence.")
    if receipt.get("project") != project:
        raise ExportError("The project has changed. Render the frames again.")
    hashes = receipt.get("png")
    if not isinstance(hashes, list) or len(hashes) != len(paths):
        raise ExportError("Frame count has changed. Render the frames again.")
    for path, expected in zip(paths, hashes, strict=True):
        if not path.is_file() or path.is_symlink() or file_digest(path) != expected:
            raise ExportError(f"Missing or changed frame {path}. Render the frames again.")


def _version(path: Path) -> tuple[int, ...] | None:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(info.st_mode):
        raise ExportError(f"Expected a regular file at {path}")
    return info.st_dev, info.st_ino, info.st_mtime_ns, info.st_size, info.st_mode


@dataclass(slots=True)
class _Pending:
    source: Path
    dest: Path
    original: tuple[int, ...] | None = field(init=False)

    def __post_init__(self) -> None:
        self.original = _version(self.dest)

    def check(self) -> None:
        if self.original != _version(self.dest):
            raise ExportError(f"Output changed during rendering: {self.dest}")


def _publish(files: Sequence[_Pending]) -> None:
    """Commit frames and related exports together, even on different volumes."""
    for item in files:
        item.check()
        if item.source.is_symlink() or not item.source.is_file() or not item.source.stat().st_size:
            raise ExportError(f"Incomplete output for {item.dest}")
        if item.original:
            item.source.chmod(item.dest.stat().st_mode & 0o777)

    if len(files) == 1:
        files[0].source.replace(files[0].dest)
        return

    completed = []
    try:
        for item in files:
            # Every staged file lives on the same volume as its destination.
            item.check()
            source, dest = item.source, item.dest
            backup = source.parent / "previous" / dest.name if item.original else None
            completed.append((item, backup, _version(source)))
            if backup:
                backup.parent.mkdir(exist_ok=True)
                dest.replace(backup)
            source.replace(dest)
    except BaseException as error:
        failures = []
        for item, backup, expected in reversed(completed):
            dest = item.dest
            try:
                if item.source.exists() and not (backup and backup.exists()):
                    continue
                current = _version(dest)
                if current is not None and current != expected:
                    raise OSError("Output changed during publication")
                if backup:
                    backup.replace(dest)
                else:
                    dest.unlink(missing_ok=True)
            except (OSError, ExportError) as exc:
                detail = f"{dest} ({exc})"
                if backup:
                    detail += f", recovery copy {backup}"
                failures.append(detail)
        if failures:
            raise ExportError("Could not restore " + ", ".join(failures)) from error
        raise


@contextmanager
def _workspace(work: Path) -> Iterator[None]:
    try:
        yield
    except BaseException:
        # Leave recovery files intact if the rollback itself was interrupted.
        saved = work / "previous"
        if not saved.exists() or not any(saved.iterdir()):
            shutil.rmtree(work)
        raise
    else:
        shutil.rmtree(work)


@contextmanager
def staged_frames(
    directory: Path,
    count: int,
    project: str | None = None,
    *,
    related: Sequence[_Pending] = (),
) -> Iterator[list[Path]]:
    """Keep the previous sequence on rendering, write or rename failure."""
    if count < 1:
        raise ExportError("Expected a non-empty frame sequence")
    directory.mkdir(parents=True, exist_ok=True)
    work = directory / WRITING
    try:
        work.mkdir()
    except FileExistsError as exc:
        raise ExportError(f"Unfinished frame export in {directory}") from exc
    with _workspace(work):
        paths = frame_paths(directory, count)
        targets = [*paths, directory / MANIFEST]
        pending = [_Pending(work / target.name, target) for target in targets]
        if set(directory.glob("frame_*.png")).difference(paths):
            raise ExportError("Extra frames would remain. Choose a fresh directory.")
        staged = frame_paths(work, count)
        yield staged
        if not all(path.is_file() and path.stat().st_size for path in staged):
            raise ExportError("Incomplete frame sequence")
        receipt = {"version": 1, "project": project, "png": [file_digest(p) for p in staged]}
        text = json.dumps(receipt) + "\n"
        if (work / MANIFEST).write_text(text, encoding="utf-8") != len(text):
            raise ExportError("Incomplete frame manifest")
        _publish([*pending, *related])


@contextmanager
def staged_render(
    outputs: list[Path], frames_dir: Path | None, count: int
) -> Iterator[tuple[list[Path], list[Path]]]:
    """Stage a primary file, its optional sibling SRT and optional external PNGs."""
    parent = outputs[0].parent
    parent.mkdir(parents=True, exist_ok=True)
    work = Path(mkdtemp(prefix=".voxgraph-", dir=parent))
    with _workspace(work):
        temporary = [work / path.name for path in outputs]
        related = [_Pending(src, dest) for src, dest in zip(temporary, outputs, strict=True)]
        if frames_dir is None:
            yield temporary, []
            _publish(related)
        else:
            with staged_frames(frames_dir, count, related=related) as frames:
                yield temporary, frames
