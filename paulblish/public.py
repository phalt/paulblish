"""The ``public/`` folder: files copied unchanged to the site root (robots.txt, .well-known/, ...)."""

import shutil
from dataclasses import dataclass
from pathlib import Path

from paulblish.scanner import SkippedFile

PUBLIC_DIR = "public"

# Other dotfiles (.DS_Store, .env, .git) are never published
ALLOWED_DOT_NAMES = {".well-known", ".nojekyll"}


@dataclass
class PublicFile:
    source_path: Path
    relative_path: Path  # to the vault
    output_rel: Path  # to the output directory


def find_public_dir(source_dir: Path, output_dir: Path, slides_dir: Path | None = None) -> Path | None:
    """Return the vault's public directory, unless the site is being built into it or it holds the slides."""
    public_dir = source_dir / PUBLIC_DIR
    if not public_dir.is_dir() or public_dir == slides_dir or output_dir.is_relative_to(public_dir.resolve()):
        return None
    return public_dir


def scan_public(public_dir: Path, source_dir: Path) -> tuple[list[PublicFile], list[SkippedFile]]:
    """List every file to copy. Markdown files are copied too, not rendered."""
    files: list[PublicFile] = []
    skipped: list[SkippedFile] = []
    for path in sorted(p for p in public_dir.rglob("*") if p.is_file()):
        relative_path = path.relative_to(source_dir)
        output_rel = path.relative_to(public_dir)
        if any(part.startswith(".") and part not in ALLOWED_DOT_NAMES for part in output_rel.parts):
            skipped.append(SkippedFile(path=relative_path, reason="hidden file"))
        else:
            files.append(PublicFile(source_path=path, relative_path=relative_path, output_rel=output_rel))
    return files, skipped


def remove_previous(output_dir: Path, previous: dict[str, str]) -> None:
    """Delete the files the last build copied (manifest ``{source: output}``) and directories left empty.

    Run before writing. Deleted sources then leave nothing behind, and any file that ``copy_public`` finds
    in its way came from somewhere else.
    """
    for output_rel in previous.values():
        path = output_dir / output_rel
        if not path.is_file():
            continue
        path.unlink()
        for parent in path.parents:
            if parent == output_dir or any(parent.iterdir()):
                break
            parent.rmdir()


def copy_public(files: list[PublicFile], output_dir: Path) -> tuple[list[Path], list[str]]:
    """Copy the files over the finished site. Returns (written paths, warnings)."""
    written: list[Path] = []
    warnings: list[str] = []
    for file in files:
        dest = output_dir / file.output_rel
        if dest.is_dir():
            warnings.append(
                f"{file.relative_path}: not copied, /{file.output_rel.as_posix()} is a directory in the site"
            )
            continue
        try:
            dest.parent.mkdir(parents=True, exist_ok=True)
        except (FileExistsError, NotADirectoryError):
            parent = file.output_rel.parent.as_posix()
            warnings.append(f"{file.relative_path}: not copied, /{parent} is not a directory in the site")
            continue
        if dest.exists():
            warnings.append(f"{file.relative_path}: replaces /{file.output_rel.as_posix()} already in the site")
        shutil.copy2(file.source_path, dest)
        written.append(dest)
    return written, warnings
