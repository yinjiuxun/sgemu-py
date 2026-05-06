"""Unit tests for tools.extract_dat (synthetic archives, no game files required)."""

from __future__ import annotations

import struct
import tempfile
from pathlib import Path

import pytest

from tools.extract_dat import ENTRY_SIZE, extract_one_dat, parse_dat, validate_entries


def _build_dat(files: list[tuple[str, bytes]]) -> bytes:
    """
    Build a minimal .dat: count entries + sentinel.
    Each of `files` is (name, payload). Sentinel is appended automatically.
    """
    sentinel_name = "    unzipped"
    assert len(sentinel_name) <= 13
    count = len(files) + 1
    header = struct.pack("<I", count)
    # First payload byte = after full directory
    off = 4 + count * ENTRY_SIZE
    offsets: list[int] = []
    for name, data in files:
        assert len(name) <= 13
        offsets.append(off)
        off += len(data)
    offsets.append(off)  # sentinel offset = EOF

    parts: list[bytes] = [header]
    for i, (name, _) in enumerate(files):
        raw = name.encode("ascii")[:13].ljust(13, b"\x00")
        parts.append(struct.pack("<I13s", offsets[i], raw))
    raw_sent = sentinel_name.encode("ascii")[:13].ljust(13, b"\x00")
    parts.append(struct.pack("<I13s", offsets[-1], raw_sent))
    body = b"".join(parts)
    for _, data in files:
        body += data
    return body


def test_parse_and_validate_synthetic() -> None:
    buf = _build_dat([("A.TXT", b"hello"), ("B.TXT", b"world")])
    entries, size = parse_dat(buf)
    assert len(entries) == 3  # 2 files + sentinel
    validate_entries(entries, size)
    assert entries[-1][1].strip() == "unzipped"


def test_extract_synthetic_roundtrip() -> None:
    buf = _build_dat([("A.TXT", b"hello"), ("B.TXT", b"world")])
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "test.dat"
        p.write_bytes(buf)
        out = Path(tmp) / "out"
        n, total = extract_one_dat(p, out)
        assert n == 2
        assert total == 10
        assert (out / "test" / "A.TXT").read_bytes() == b"hello"
        assert (out / "test" / "B.TXT").read_bytes() == b"world"


def test_parse_rejects_overflow_count() -> None:
    # count huge -> header_end > file
    bad = struct.pack("<I", 1_000_000)
    with pytest.raises(ValueError, match="invalid header"):
        parse_dat(bad)
