"""Unpack Shattered Galaxy .dat archives (flat offset table + 13-byte names)."""

from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path

ENTRY_SIZE = 17  # u32 offset + char[13] name


def _default_game_dir() -> Path:
    # sgemu-py/tools/extract_dat.py -> workspace root is parent of sgemu-py
    return Path(__file__).resolve().parent.parent.parent


def _default_out_dir() -> Path:
    return Path(__file__).resolve().parent.parent / "extracted"


def _sanitize_name(raw: str) -> str | None:
    """Return a safe filename or None if invalid."""
    name = raw.split("\x00", 1)[0] if "\x00" in raw else raw
    name = name.strip()
    if not name:
        return None
    if "/" in name or "\\" in name or name.startswith(".."):
        return None
    # Windows reserved device names etc. — keep simple: disallow : * ? " < > |
    for c in ':*?"<>|':
        if c in name:
            return None
    return name


def parse_dat(buf: memoryview | bytes) -> tuple[list[tuple[int, str]], int]:
    """
    Parse archive directory. Returns (entries, file_size) where each entry is (offset, name).
    Last entry is typically the '    unzipped' sentinel (offset == EOF).
    """
    n = len(buf)
    if n < 4:
        raise ValueError("file too small")
    count = struct.unpack_from("<I", buf, 0)[0]
    header_end = 4 + count * ENTRY_SIZE
    if header_end > n:
        raise ValueError(
            f"invalid header: count={count} implies header {header_end} bytes, file is {n}"
        )
    entries: list[tuple[int, str]] = []
    for i in range(count):
        off = 4 + i * ENTRY_SIZE
        file_off, raw = struct.unpack_from("<I13s", buf, off)
        name = raw.split(b"\x00", 1)[0].decode("ascii", errors="replace")
        entries.append((file_off, name))
    return entries, n


def validate_entries(entries: list[tuple[int, str]], file_size: int) -> None:
    if not entries:
        raise ValueError("empty directory")
    for file_off, _ in entries:
        if file_off < 0 or file_off > file_size:
            raise ValueError(f"offset out of bounds: {file_off} (file size {file_size})")
    # Offsets must be non-decreasing (sentinel at EOF is last)
    for i in range(len(entries) - 1):
        if entries[i][0] > entries[i + 1][0]:
            raise ValueError(
                f"offsets not monotonic: {entries[i][0]} > {entries[i + 1][0]}"
            )


def extract_one_dat(
    dat_path: Path,
    out_root: Path,
) -> tuple[int, int]:
    """
    Extract one .dat file. Returns (file_count, total_bytes_written).
    """
    buf = dat_path.read_bytes()
    entries, file_size = parse_dat(buf)
    validate_entries(entries, file_size)

    stem = dat_path.stem
    target_dir = out_root / stem
    target_dir.mkdir(parents=True, exist_ok=True)

    total_bytes = 0
    n_files = 0
    mv = memoryview(buf)

    for i in range(len(entries) - 1):
        off, raw_name = entries[i]
        next_off, _ = entries[i + 1]
        if raw_name.strip() == "unzipped":
            continue
        name = _sanitize_name(raw_name)
        if name is None:
            print(f"  skip unsafe name: {raw_name!r}", file=sys.stderr)
            continue
        if next_off < off or next_off > file_size:
            raise ValueError(f"bad slice [{off}:{next_off}] for {name!r}")
        chunk = mv[off:next_off]
        out_path = target_dir / name
        out_path.write_bytes(chunk)
        total_bytes += len(chunk)
        n_files += 1

    # Last entry should be sentinel; if not skipped above, nothing to do
    return n_files, total_bytes


def _archive_matches_only(stem: str, only: list[str] | None) -> bool:
    if not only:
        return True
    s_lower = stem.lower()
    for pat in only:
        p = pat.lower()
        if p.endswith(".dat"):
            p = p[:-4]
        if s_lower == p:
            return True
    return False


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Extract Shattered Galaxy .dat archives to per-archive folders."
    )
    parser.add_argument(
        "--game-dir",
        type=Path,
        default=_default_game_dir(),
        help="Directory containing *.dat (default: parent of sgemu-py)",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=_default_out_dir(),
        help="Output root (default: sgemu-py/extracted/)",
    )
    parser.add_argument(
        "--only",
        action="append",
        metavar="NAME",
        help="Only process archive(s) by stem or name, e.g. oml or tc.dat (repeatable)",
    )
    args = parser.parse_args(argv)

    game_dir: Path = args.game_dir.resolve()
    out_root: Path = args.out.resolve()
    only_list: list[str] | None = args.only

    if not game_dir.is_dir():
        print(f"error: game-dir is not a directory: {game_dir}", file=sys.stderr)
        return 1

    dats = sorted(game_dir.glob("*.dat"))
    if not dats:
        print(f"error: no *.dat in {game_dir}", file=sys.stderr)
        return 1

    total_archives = 0
    for dat_path in dats:
        stem = dat_path.stem
        if not _archive_matches_only(stem, only_list):
            continue
        try:
            n_files, total_bytes = extract_one_dat(dat_path, out_root)
        except (OSError, ValueError) as e:
            print(f"{dat_path.name}: ERROR: {e}", file=sys.stderr)
            return 1
        mb = total_bytes / (1024 * 1024)
        print(f"{dat_path.name}: {n_files} files, {mb:.1f} MB extracted")
        total_archives += 1

    if total_archives == 0:
        print("error: no archives matched --only filters", file=sys.stderr)
        return 1

    print(f"Done. Output under {out_root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
