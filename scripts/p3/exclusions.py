"""Opaque exclusion inventories: exporter (run by a project OWNER on their own data) and loader.

The export holds hashes only: no paths, file names, identifiers or pixels. A sidecar ``<out>.manifest.json``
records the reference revision and the populations the owner included and left out (free text written by the
owner; keep names of sealed items out of it).

    python -m scripts.p3.exclusions export --project SCOPE --images DIR [--images DIR2] \
        [--source-ids ids.txt] [--family-ids families.txt] --out SCOPE.jsonl

The benchmark side picks up ``private/p3/isolation/exclusions/<Project>.jsonl`` automatically.
An export never proves completeness: a project with only opaque data is reported PARTIAL.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from .common import read_jsonl, sha256_bytes, nfc, write_json, write_jsonl
from .isolation import IMG_EXT, fingerprint_file

HASH_KINDS = ("file_sha256", "pixel_sha256", "source_id_sha256", "family_id_sha256", "fingerprint")


def hid(value: str) -> str:
    return sha256_bytes(nfc(value).strip().encode())


def export(images: list[Path], source_ids: Path | None = None, family_ids: Path | None = None) -> list[dict]:
    rows = set()
    for root in images:
        for p in sorted(Path(root).rglob("*")):
            if p.is_file() and not p.is_symlink() and p.suffix.lower() in IMG_EXT:
                fp = fingerprint_file(p)
                rows.add(("file_sha256", fp["file_sha256"]))
                rows.add(("pixel_sha256", fp["pixel_sha256"]))
                rows.add(("fingerprint", ":".join([fp["ahash"], fp["dhash"], fp["phash"], *fp["windows"]])))
    for kind, f in (("source_id_sha256", source_ids), ("family_id_sha256", family_ids)):
        if f:
            rows |= {(kind, hid(x)) for x in Path(f).read_text(encoding="utf8").splitlines() if x.strip()}
    return [{"kind": k, "value": v} for k, v in sorted(rows)]


def manifest(rows: list[dict], project: str, revision: str, included: list[str], excluded: list[str]) -> dict:
    return {"project": project, "reference_revision": revision, "included_populations": included,
            "excluded_populations": excluded, "owner_declares_complete": not excluded,
            "rows_by_kind": {k: sum(r["kind"] == k for r in rows) for k in HASH_KINDS}}


def load(path: Path) -> dict:
    """{"entries": [fingerprint entries], "source_id_sha256": set, ...}; rejects anything non-opaque."""
    out: dict = {k: set() for k in HASH_KINDS}
    for r in read_jsonl(path):
        k, v = r.get("kind"), str(r.get("value", ""))
        if set(r) != {"kind", "value"} or k not in HASH_KINDS or not all(c in "0123456789abcdef:" for c in v):
            raise ValueError("not an opaque exclusion row")
        out[k].add(v)
    out["entries"] = []
    for v in sorted(out["fingerprint"]):
        a, d, p, *w = v.split(":")
        out["entries"].append({"name": "opaque", "ahash": a, "dhash": d, "phash": p, "windows": w})
    out["entries"] += [{"name": "opaque", "file_sha256": None, "pixel_sha256": x, "ahash": "0" * 16,
                        "dhash": "0" * 16, "phash": "0" * 16, "exact_only": True} for x in sorted(out["pixel_sha256"])]
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["export"])
    ap.add_argument("--project", required=True)
    ap.add_argument("--images", type=Path, action="append", default=[])
    ap.add_argument("--source-ids", type=Path)
    ap.add_argument("--family-ids", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--revision", required=True, help="commit, release or date of the reference data")
    ap.add_argument("--included", action="append", required=True, help="population covered (repeatable)")
    ap.add_argument("--excluded", action="append", default=[], help="population NOT covered (repeatable)")
    a = ap.parse_args(argv)
    rows = export(a.images, a.source_ids, a.family_ids)
    write_jsonl(a.out, rows, exist_ok=False)
    write_json(a.out.with_suffix(".manifest.json"),
               manifest(rows, a.project, a.revision, a.included, a.excluded), exist_ok=False)
    print(a.project, len(rows), "opaque rows ->", a.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
