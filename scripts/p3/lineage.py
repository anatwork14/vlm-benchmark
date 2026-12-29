"""Source-document lineage: identifiers listed in authorized reference directories, content/lineage groups,
and identifier-based adjudication of image suspects. No image similarity decides anything here.

Only identifier forms whose mapping to P3 records was checked are used:
  CORD  ``cord[_v2]_<split>_<n>``  -> CORD record ``<split>-<shard>-<n>`` (38/38 saved STARLIGHT images pixel-identical)
  SROIE ``X<11 digits>``           -> SROIE original_source_id
  ChartQA ``multi_col_<n>.png`` / ``two_col_<n>.png`` -> ChartQA image name
A mention in a manifest counts as exposure (conservative). Sealed-named paths are never read.
"""
from __future__ import annotations

import re
from collections import defaultdict
from pathlib import Path

from .isolation import IMG_EXT, UnionFind, is_sealed_path
from .common import sha256_bytes

TEXT_EXT = {".json", ".jsonl", ".csv", ".tsv", ".txt", ".yaml", ".yml", ".md"}
MAX_TEXT = 400_000_000
PATTERNS = {
    "cord": re.compile(r"cord(?:_v2)?[_-](train|test|val|validation|dev)[_-](\d{3,})", re.I),
    "sroie": re.compile(r"(?<![A-Za-z0-9])(X\d{11})(?!\d)"),
    "chartqa": re.compile(r"(?<![A-Za-z0-9])((?:multi|two)_col_\d+)(?!\d)"),
}
_SPLIT = {"validation": "val", "dev": "val"}


def keys_in(text: str) -> set[tuple]:
    out = {("cord", _SPLIT.get(s.lower(), s.lower()), int(n)) for s, n in PATTERNS["cord"].findall(text)}
    out |= {("sroie", x) for x in PATTERNS["sroie"].findall(text)}
    out |= {("chartqa", x) for x in PATTERNS["chartqa"].findall(text)}
    return out


def doc_key(d: dict) -> tuple | None:
    src, oid = d["source_dataset"], d["original_source_id"]
    if src == "CORD":
        split, _, iid = oid.split("-")
        return ("cord", split, int(iid))
    if src == "SROIE":
        return ("sroie", oid)
    if src == "ChartQA":
        return ("chartqa", oid.split("/")[-1].rsplit(".", 1)[0])
    return None


def scan_identifiers(dirs: list[Path]) -> dict:
    """{"keys": {key: first file that names it}, "files_read", "files_skipped"}; reads text files and file names."""
    keys, read, skipped = {}, 0, []
    for d in map(Path, dirs):
        if not d.is_dir() or is_sealed_path(d):
            continue
        for p in sorted(d.rglob("*")):
            rel = p.relative_to(d)
            if p.is_symlink() or not p.is_file() or is_sealed_path(rel):
                continue
            found = keys_in(rel.as_posix()) if p.suffix.lower() in IMG_EXT | TEXT_EXT else set()
            if p.suffix.lower() in TEXT_EXT:
                if p.stat().st_size > MAX_TEXT:
                    skipped.append(rel.as_posix())
                else:
                    found |= keys_in(p.read_text(encoding="utf8", errors="ignore"))
                    read += 1
            for k in found:
                keys.setdefault(k, str(p))
    return {"keys": keys, "files_read": read, "files_skipped": skipped}


def lineage_groups(docs: list[dict], derived_pairs: list[tuple[str, str]] = ()) -> dict:
    """{"content": {cid: id}, "lineage": {cid: id}}. content = identical pixels/bytes or confirmed derivation;
    lineage = content plus shared original document. Templates, issuers and weak similarity join neither."""
    out = {}
    for name, fields in (("content", ("pixel_sha256", "file_sha256")),
                         ("lineage", ("pixel_sha256", "file_sha256", "document_family_id", "upstream_source_id"))):
        uf, first = UnionFind(), {}
        for d in docs:
            cid = d["canonical_document_id"]
            uf.find(cid)
            for f in fields:
                v = d.get(f)
                if v and v != "UNKNOWN":
                    uf.union(first.setdefault((f, v), cid), cid)
        for a, b in derived_pairs:
            uf.union(a, b)
        out[name] = {d["canonical_document_id"]: name[:3] + "-" + sha256_bytes(uf.find(d["canonical_document_id"]).encode())[:12]
                     for d in docs}
    return out


def adjudicate(doc: dict, ref_names: list[str], identity, listed: str | None) -> dict:
    """Verdict for one candidate against one reference set.

    identity(ref_name) -> set of lineage keys the reference image is authoritatively tied to (may be empty).
    same_source: the reference set names the candidate's own document, or a suspect image is tied to it.
    distinct:    every suspect image is tied only to other identified documents.
    unresolved:  anything else (goes to a human)."""
    mine = doc_key(doc)
    if listed:
        return {"verdict": "same_source", "basis": "identifier_listed_in_reference", "evidence": listed}
    if not ref_names:
        return {"verdict": "unresolved", "basis": "no_suspect_reference_recorded"}
    ids = [identity(r) for r in ref_names]
    if mine and any(mine in i for i in ids):
        return {"verdict": "same_source", "basis": "suspect_image_tied_to_same_document"}
    if mine and all(i and mine not in i for i in ids):
        return {"verdict": "distinct", "basis": "all_suspects_tied_to_other_documents", "suspects": len(ids)}
    return {"verdict": "unresolved", "basis": "suspect_without_authoritative_identity",
            "unidentified": sum(not i for i in ids), "suspects": len(ids)}


def reference_identity(pixel_to_keys: dict, ref_pixel: dict):
    """identity() for reference image paths: ids in the path, else a P3 record with identical pixels."""
    def identity(name: str) -> set:
        found = keys_in(name)
        px = ref_pixel.get(name)
        return found | pixel_to_keys.get(px, set())
    return identity
