"""Validation of a canonical P3 build directory. Returns coded errors; never mutates data.

Layout::
    documents.jsonl  annotations/{ocr,kie,vqa}.jsonl  images/...
    [requests.jsonl + requests_private.jsonl]  [isolation_report.json]
"""
from __future__ import annotations

import io
import os
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

from PIL import Image

from . import schema
from .common import INFERENCE_AUTHORIZED, image_fingerprint, read_json, read_jsonl
from .requests import check_requests

CODES = ("E_DUP_CANON_ID", "E_DUP_QUESTION_ID", "E_MISSING_IMAGE", "E_CORRUPT_IMAGE", "E_DIM_MISMATCH",
         "E_HASH_MISMATCH", "E_SCHEMA", "E_ANNOTATION", "E_UTF8", "E_NFC", "E_BBOX", "E_COORD_CONVERSION",
         "E_PROVENANCE", "E_DUP_ALIAS", "E_FAMILY_LEAK", "E_GROUP_LEAK", "E_CROSS_PROJECT_EXACT",
         "E_CROSS_PROJECT_DERIVED", "E_NO_ISOLATION", "E_LICENSE", "E_UNAUTHORIZED_INFERENCE",
         "E_REQUEST_LEAK", "E_ORPHAN_ANNOTATION", "E_PATH_ESCAPE")


def _err(errs, code, msg):
    assert code in CODES
    errs.append(f"{code}: {msg}")


def validate_build(build: Path, *, require_isolation: bool = True, check_pixels: bool = True,
                   isolation_dir: Path | None = None) -> dict:
    build = Path(build).resolve()
    errs: list[str] = []
    warns: list[str] = []
    try:
        docs = read_jsonl(build / "documents.jsonl")
    except (ValueError, UnicodeDecodeError) as e:
        return {"errors": [f"E_UTF8: documents.jsonl {e}"], "warnings": [], "documents": 0}

    ids = Counter(d.get("canonical_document_id") for d in docs)
    for k, n in ids.items():
        if n > 1:
            _err(errs, "E_DUP_CANON_ID", f"{k} x{n}")
    byid = {d["canonical_document_id"]: d for d in docs if isinstance(d, dict) and d.get("canonical_document_id")}
    alias = defaultdict(list)
    for d in docs:
        try:
            schema.validate_doc(d)
        except schema.SchemaError as e:
            msg = str(e)
            code = "E_PROVENANCE" if "provenance" in msg else (
                "E_LICENSE" if "license" in msg else (
                    "E_UNAUTHORIZED_INFERENCE" if "inference_authorization" in msg else "E_SCHEMA"))
            _err(errs, code, msg)
            continue
        cid = d["canonical_document_id"]
        alias[(d["source_dataset"], d["original_source_id"], d["page_id"])].append(cid)
        img = (build / d["image_path"]).resolve()
        if not img.is_relative_to(build):
            _err(errs, "E_PATH_ESCAPE", cid); continue
        if not img.is_file():
            _err(errs, "E_MISSING_IMAGE", cid); continue
        if check_pixels:
            try:
                fp = image_fingerprint(img.read_bytes())
            except Exception as e:  # noqa: BLE001 - any decode failure is corruption
                _err(errs, "E_CORRUPT_IMAGE", f"{cid}: {type(e).__name__}"); continue
            if (fp["width"], fp["height"]) != (d["image_width"], d["image_height"]):
                _err(errs, "E_DIM_MISMATCH", f"{cid}: record {d['image_width']}x{d['image_height']} decoded {fp['width']}x{fp['height']}")
            if fp["file_sha256"] != d["file_sha256"] or fp["pixel_sha256"] != d["pixel_sha256"]:
                _err(errs, "E_HASH_MISMATCH", cid)
    for k, v in alias.items():
        if len(v) > 1:
            _err(errs, "E_DUP_ALIAS", f"{k} -> {sorted(v)}")

    # annotations
    ann = build / "annotations"
    qids = Counter()
    for name, fn in (("ocr", "ocr"), ("kie", "kie"), ("vqa", "vqa")):
        p = ann / f"{name}.jsonl"
        if not p.exists():
            continue
        try:
            rows = read_jsonl(p)
        except (ValueError, UnicodeDecodeError) as e:
            _err(errs, "E_UTF8", f"{p.name}: {e}"); continue
        for r in rows:
            cid = r.get("canonical_document_id")
            d = byid.get(cid)
            if d is None:
                _err(errs, "E_ORPHAN_ANNOTATION", f"{name}:{cid}"); continue
            w, h = d["image_width"], d["image_height"]
            try:
                if name == "ocr":
                    schema.validate_ocr_page(r, w, h)
                elif name == "kie":
                    schema.validate_kie(r)
                else:
                    qids[r.get("question_id")] += 1
                    schema.validate_qa(r, w, h)
            except schema.SchemaError as e:
                m = str(e)
                code = ("E_BBOX" if "out of bounds" in m else "E_COORD_CONVERSION" if "conversion" in m else
                        "E_NFC" if "nfc" in m.lower() else "E_PROVENANCE" if "provenance" in m else "E_ANNOTATION")
                _err(errs, code, m)
    for k, n in qids.items():
        if n > 1:
            _err(errs, "E_DUP_QUESTION_ID", f"{k} x{n}")

    # leakage: family / group must not straddle roles or original splits
    fam_roles, grp_roles = defaultdict(set), defaultdict(set)
    for d in docs:
        if "document_family_id" in d:
            fam_roles[d["document_family_id"]].add((d.get("role", "evaluation_candidate"), d.get("original_split")))
            if d.get("role") != "quarantine":  # quarantine follows source lineage, not split groups
                grp_roles[d.get("split_group_id")].add(d.get("role", "evaluation_candidate"))
    upstream = 0
    for f, v in fam_roles.items():
        roles, splits = {r for r, _ in v}, {s for _, s in v}
        if len(splits) > 1:
            upstream += 1
            warns.append(f"W_UPSTREAM_SPLIT_CONFLICT: {f} spans publisher splits {sorted(map(str, splits))}")
        # benchmark leakage: roles straddled, or a publisher-conflicted family reaching evaluation
        if len(roles) > 1 or (len(splits) > 1 and roles & {"evaluation_candidate", "frozen_evaluation"}):
            _err(errs, "E_FAMILY_LEAK", f"{f} spans {sorted(map(str, v))}")
    for g, v in grp_roles.items():
        if len(v) > 1:
            _err(errs, "E_GROUP_LEAK", f"{g} spans roles {sorted(v)}")

    # isolation
    iso = (Path(isolation_dir) if isolation_dir else build) / "isolation_report.json"
    if iso.exists():
        rep = read_json(iso)
        ov = iso.parent / "lineage_overlay.json"
        if ov.exists():
            overlay = read_json(ov)
            for d in docs:
                d.update({k: v for k, v in overlay.get(d["canonical_document_id"], {}).items()
                          if k in ("lineage_status", "split_group_id", "role")})
        hold = set(rep.get("exact_overlap_candidates", []))
        derived = set(rep.get("derived_overlap_candidates", []))
        for d in docs:
            cid = d["canonical_document_id"]
            ok_state = d.get("lineage_status") in ("quarantined", "cross_project_hold") or d.get("role") in ("quarantine",)
            if cid in hold and not ok_state:
                _err(errs, "E_CROSS_PROJECT_EXACT", cid)
            if cid in derived and d.get("role") == "frozen_evaluation":
                _err(errs, "E_CROSS_PROJECT_DERIVED", cid)
        if rep.get("missing_references") and any(d.get("role") == "frozen_evaluation" for d in docs):
            _err(errs, "E_NO_ISOLATION", "frozen_evaluation with missing reference inventories")
    elif require_isolation:
        _err(errs, "E_NO_ISOLATION", "isolation_report.json missing")

    # authorization
    if INFERENCE_AUTHORIZED or os.environ.get("INFERENCE_AUTHORIZED", "false").lower() == "true":
        _err(errs, "E_UNAUTHORIZED_INFERENCE", "INFERENCE_AUTHORIZED is not false")
    for d in docs:
        if d.get("clearance", {}).get("cleared") and d.get("lineage_status") != "cross_project_clear":
            _err(errs, "E_UNAUTHORIZED_INFERENCE", f"{d.get('canonical_document_id')} cleared without lineage clearance")

    # requests
    rq, rp = build / "requests.jsonl", build / "requests_private.jsonl"
    if rq.exists():
        if not rp.exists():
            _err(errs, "E_REQUEST_LEAK", "requests.jsonl without requests_private.jsonl (cannot verify)")
        else:
            src = {r["id"]: r for r in read_jsonl(rp)}
            for m in check_requests(read_jsonl(rq), src):
                _err(errs, "E_REQUEST_LEAK", m)
    codes = {e.split(":")[0] for e in errs}
    iso_codes = {"E_CROSS_PROJECT_EXACT", "E_CROSS_PROJECT_DERIVED", "E_NO_ISOLATION"}
    split_codes = {"E_FAMILY_LEAK", "E_GROUP_LEAK"}
    outcomes = {
        "source_integrity": "FAIL" if codes - iso_codes - split_codes - {"E_UNAUTHORIZED_INFERENCE"} else "PASS",
        "upstream_split_conflicts": {"state": "PRESENT" if upstream else "NONE", "families": upstream},
        "benchmark_split_integrity": "FAIL" if codes & split_codes else "PASS",
        "cross_project_isolation": "FAIL" if codes & iso_codes else "NOT_ESTABLISHED",
        "release_authorization": "NOT_AUTHORIZED",
    }
    return {"errors": errs, "warnings": warns, "documents": len(docs), "outcomes": outcomes,
            "error_codes": dict(Counter(e.split(":")[0] for e in errs))}
