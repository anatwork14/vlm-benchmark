"""Offline contamination screen. Never opens answer keys or grants clearance."""
import argparse
import json
import os
from collections import Counter, defaultdict
from pathlib import Path

from docfaith.evaluate import load
from scripts.qualify import compute_hashes_from_bytes

ROOT = Path("private/p1/p1-3-v1")
SIZES = {"vietfin_ocr": 100, "sroie_ocr": 100, "mmdoc_vqa": 827}
EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp"}


def fingerprint(path):
    h = compute_hashes_from_bytes(path.read_bytes())
    return h["pixel_sha256"], int(h["dhash"], 16)


def local_index(root):
    groups = {}
    paths = {}
    sources = defaultdict(set)
    records = []
    for name, size in SIZES.items():
        folder = root / "datasets" / name
        rows = load(folder / "manifest_candidates.jsonl")
        if len(rows) != size:
            raise ValueError("unexpected inventory: " + name)
        for r in rows.values():
            path = (folder / r["image"]).resolve()
            if not path.is_relative_to(root.parent.resolve()):
                raise ValueError("unexpected image root")
            if path not in paths:
                paths[path] = fingerprint(path)
            pixel, dh = paths[path]
            group = r["split_group_id"]
            if groups.setdefault(pixel, group) != group:
                raise ValueError("fragmented image identity")
            sources[pixel].add(r.get("sub_task", name))
            records.append((pixel, group))
    if len(groups) != 498:
        raise ValueError("unexpected canonical population")
    return dict(paths.values()), groups, sources, records


def inspect_reference(index, directory):
    counts = Counter()
    exact, near = set(), set()
    if not directory or not directory.is_dir():
        return {"state": "MISSING"}, exact, near
    for p in sorted(directory.rglob("*")):
        if p.is_symlink() or p.suffix.lower() not in EXTENSIONS or not p.is_file():
            continue
        try:
            digest, dh = fingerprint(p)
        except (ValueError, OSError):
            counts["unreadable"] += 1
            continue
        counts["decoded"] += 1
        if digest in index:
            exact.add(digest)
        near.update(k for k, h in index.items() if k != digest and (h ^ dh).bit_count() <= 6)
    state = "PARTIAL" if counts["decoded"] else "EMPTY"
    return dict(counts, state=state, exact_images=len(exact), possible_images=len(near-exact)), exact, near-exact


def audit(root, references):
    index, groups, families, records = local_index(root)
    reasons = defaultdict(set)
    for pixel, names in families.items():
        if "DocVQA" in names:
            reasons[groups[pixel]].add("STARLIGHT:shared_source_DocVQA")
    coverage = {}
    for name in ("STARLIGHT", "BIND"):
        info, exact, near = inspect_reference(index, references.get(name))
        coverage[name] = info
        for pixel in exact:
            reasons[groups[pixel]].add(name + ":exact")
        for pixel in near:
            reasons[groups[pixel]].add(name + ":possible")
    return {
        "state": "BLOCKED_PENDING_LINEAGE_REVIEW",
        "cleared_for_transfer_or_confirmation": 0,
        "canonical_images": len(index),
        "reference_coverage": coverage,
        "flagged_images": sum(g in reasons for g in groups.values()),
        "flagged_document_or_qa_rows": sum(g in reasons for _, g in records),
        "held_groups": {g: sorted(v) for g, v in reasons.items()},
    }


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--starlight", type=Path)
    parser.add_argument("--bind", type=Path)
    args = parser.parse_args()
    report = audit(ROOT, {"STARLIGHT": args.starlight, "BIND": args.bind})
    out = ROOT.parent / "isolation"
    out.mkdir(exist_ok=True)
    data = json.dumps(report, sort_keys=True, indent=2)
    from hashlib import sha256
    path = out / (sha256(data.encode()).hexdigest() + ".json")
    if not path.exists():
        with path.open("x") as f:
            f.write(data)
    print(path)
    report.pop("held_groups")
    print(json.dumps(report, indent=2))
    raise SystemExit(2)


if __name__ == "__main__":
    main()
