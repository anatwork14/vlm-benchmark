"""Shared P3 helpers: paths, hashing, atomic writes, deterministic JSON.

All private artifacts live under P3_ROOT (default ``private/p3``) which is
git-ignored. Nothing here touches P1/P2 artifacts except read-only access via
``p1_root()``.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import tempfile
import unicodedata
from pathlib import Path

import numpy as np
from PIL import Image

INFERENCE_AUTHORIZED = False  # hard-coded; P3 never authorizes inference.

SUBDIRS = ("cache", "raw", "inventory", "canonical", "annotations", "quarantine",
           "isolation", "review", "manifests", "reports")


def p3_root() -> Path:
    return Path(os.environ.get("P3_ROOT", "private/p3")).resolve()


def p1_root() -> Path:
    """Read-only reference to P1 private artifacts."""
    env = os.environ.get("P1_ROOT")
    if env:
        return Path(env).resolve()
    local = Path("private/p1")
    return (local if local.exists() else Path("/home/anbui/projects/vlm-benchmark/private/p1")).resolve()


def sub(name: str) -> Path:
    if name not in SUBDIRS:
        raise ValueError("unknown P3 subdir " + name)
    p = p3_root() / name
    p.mkdir(parents=True, exist_ok=True)
    return p


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def sha256_file(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def git_blob_sha1(path: Path) -> str:
    """Git blob object id (verifies non-LFS Hugging Face / GitHub files)."""
    p = Path(path)
    h = hashlib.sha1()
    h.update(b"blob %d\0" % p.stat().st_size)
    with p.open("rb") as f:
        while True:
            b = f.read(1 << 20)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def canonical_json(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def atomic_write_text(path: Path, text: str, *, exist_ok: bool = True) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and not exist_ok:
        raise FileExistsError(path)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tmp-")
    try:
        with os.fdopen(fd, "w", encoding="utf8", newline="\n") as f:
            f.write(text)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def write_json(path: Path, data, *, exist_ok: bool = True) -> None:
    atomic_write_text(path, json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True,
                                       allow_nan=False) + "\n", exist_ok=exist_ok)


def write_jsonl(path: Path, rows, *, exist_ok: bool = True) -> None:
    atomic_write_text(path, "".join(canonical_json(r) + "\n" for r in rows), exist_ok=exist_ok)


def read_jsonl(path: Path) -> list[dict]:
    out = []
    with Path(path).open(encoding="utf8", errors="strict") as f:
        for i, line in enumerate(f, 1):
            if line.strip():
                try:
                    out.append(json.loads(line))
                except json.JSONDecodeError as e:
                    raise ValueError(f"{path}:{i}: invalid JSON ({e})") from e
    return out


def read_json(path: Path):
    return json.loads(Path(path).read_text(encoding="utf8"))


def tree_digest(files: dict[str, str]) -> str:
    """Deterministic digest of {relative_path: sha256}."""
    h = hashlib.sha256()
    for k in sorted(files):
        h.update(k.encode() + b"\0" + files[k].encode() + b"\n")
    return h.hexdigest()


def _bits_hex(bits) -> str:
    v = 0
    for b in bits:
        v = (v << 1) | int(bool(b))
    return f"{v:016x}"


def image_fingerprint(raw: bytes) -> dict:
    """Decode once; return identity hashes compatible with P1 (pixel_sha256 formula
    is sha256(str(size)+RGB bytes)) plus aHash/dHash/pHash (64-bit hex)."""
    with Image.open(io.BytesIO(raw)) as im:
        im.load()
        size, fmt, mode = im.size, im.format, im.mode
        rgb = im.convert("RGB")
        px = hashlib.sha256(str(size).encode() + rgb.tobytes()).hexdigest()
        gray = rgb.convert("L")
        a = np.asarray(gray.resize((8, 8), Image.Resampling.BILINEAR), dtype=np.float32)
        d = np.asarray(gray.resize((9, 8), Image.Resampling.BILINEAR), dtype=np.float32)
        # pHash: 32x32 DCT, top-left 8x8 (excluding DC for the median)
        g32 = np.asarray(gray.resize((32, 32), Image.Resampling.LANCZOS), dtype=np.float64)
        n = 32
        k = np.arange(n)
        dct = np.cos(np.pi * (2 * k[None, :] + 1) * k[:, None] / (2 * n))
        coef = dct @ g32 @ dct.T
        low = coef[:8, :8].flatten()
        med = np.median(low[1:])
        return {
            "width": size[0], "height": size[1], "format": fmt, "mode": mode,
            "file_bytes": len(raw), "file_sha256": hashlib.sha256(raw).hexdigest(),
            "pixel_sha256": px,
            "ahash": _bits_hex((a >= a.mean()).flatten()),
            "dhash": _bits_hex((d[:, 1:] > d[:, :-1]).flatten()),
            "phash": _bits_hex(low > med),
        }


def hamming_hex(a: str, b: str) -> int:
    return (int(a, 16) ^ int(b, 16)).bit_count()
