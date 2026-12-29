"""Standardize adapter output into an immutable canonical build directory.

    python -m scripts.p3.build --adapters VietFinTab[,..] --out private/p3/canonical/<id>

Deterministic: ids derive from source ids; outputs sorted; a content inventory
(path -> sha256) is written so two runs can be compared byte for byte.
Never authorizes inference; never marks anything cleared.
"""
from __future__ import annotations

import argparse
import shutil
import sys
from collections import Counter
from pathlib import Path

from . import isolation, schema
from .adapters.base import stable_id
from .common import canonical_json
from .common import nfc as nfc_
from .common import (read_json, sha256_file, tree_digest, write_json, write_jsonl, image_fingerprint,
                     p3_root)
from .counts import tally
from .qa import answer_type, classify_question
from .splits import assign_roles
from .stats import doc_features, summarize

DECISIONS = Path("data/p3/source_decisions.json")


ADAPTER_MODULES = {"VietFinTab": "vietfintab", "SROIE": "sroie", "CORD": "cord", "MMDocBench": "mmdocbench",
                   "TAT-DQA": "tatdqa", "ChartQA": "chartqa", "VietnameseTableVQA": "vietnamesetablevqa",
                   "VnPDFFinancial": "vnpdffinancial"}


def load_adapter(name: str, raw_root: Path, limit=None):
    import importlib
    mod = importlib.import_module(f"scripts.p3.adapters.{ADAPTER_MODULES[name]}")
    return mod.ADAPTER(raw_root, limit=limit)


def pii_flags(texts: list[str]) -> dict:
    from scripts.qualify import scan_pii
    return scan_pii(texts)


def _words(t) -> str:
    return " ".join(nfc_(str(t)).split())


def quarantine_invalid(docs: list[dict], ocr_rows: list[dict], qa_rows: list[dict]):
    """Divert annotations that must not be used; nothing is repaired or invented.

    QA identity is (page, question text): identical repeats are counted once (preferring the
    source-native copy) and logged; different answers to the same question are all diverted;
    empty answers to answerable questions are diverted. Several different questions on one
    image are all kept. OCR pages failing schema validation are diverted."""
    size = {d["canonical_document_id"]: (d["image_width"], d["image_height"]) for d in docs}
    bad, ocr, byq, collapsed, qa = [], [], {}, [], []
    for r in ocr_rows:
        try:
            schema.validate_ocr_page(r, *size[r["canonical_document_id"]])
            ocr.append(r)
        except schema.SchemaError as e:
            bad.append({"task": "ocr", "reason": str(e), "row": r})
    for q in qa_rows:
        if q.get("answerability", "answerable") == "answerable" and not any(_words(a) for a in q["answers_original"]):
            bad.append({"task": "vqa", "reason": "empty_answer", "row": q})
            continue
        byq.setdefault((q["canonical_document_id"], _words(q["question_original"])), []).append(q)
    for (cid, _), rows in byq.items():
        if len({canonical_json(sorted({_words(a) for a in q["answers_original"]})) for q in rows}) > 1:
            bad += [{"task": "vqa", "reason": "conflicting_answers_for_question", "row": q} for q in rows]
            continue
        rows = sorted(rows, key=lambda q: (q.get("provenance") != "source_native", canonical_json(q)))
        qa.append(rows[0])
        if len(rows) > 1:
            collapsed.append({"task": "vqa", "reason": "identical_repeat", "question_id": rows[0]["question_id"],
                              "canonical_document_id": cid, "dropped_rows": len(rows) - 1,
                              "dropped_ids": [q["question_id"] for q in rows[1:]]})
    for task, key, kept in (("ocr", ("ocr_regions", "ocr_transcript"), ocr), ("vqa", ("vqa",), qa)):
        have = {r["canonical_document_id"] for r in kept}
        lost = {b["row"]["canonical_document_id"] for b in bad if b["task"] == task} - have
        for d in docs:
            if d["canonical_document_id"] in lost:
                for k in key:
                    if k in d["annotation_types"]:
                        d["annotation_types"][k] = "unavailable"
                        d["annotation_provenance"].pop(k, None)
    return ocr, qa, sorted(bad, key=canonical_json), sorted(collapsed, key=canonical_json)


def build(adapters: list[tuple[str, Path]], out: Path, *, limit=None, decisions: dict | None = None) -> dict:
    out = Path(out)
    if out.exists() and any(out.iterdir()):
        raise FileExistsError(f"{out} exists (builds are immutable)")
    (out / "images").mkdir(parents=True)
    (out / "annotations").mkdir()
    decisions = decisions if decisions is not None else (read_json(DECISIONS) if DECISIONS.exists() else {})
    docs, ocr_rows, kie_rows, qa_rows = [], [], [], []
    seen_ids = set()
    for name, raw_root in adapters:
        ad = load_adapter(name, raw_root, limit)
        policy = decisions.get(name, {})
        for it in ad.items():
            d = dict(it["doc"])
            raw = it["image_bytes"]
            fp = image_fingerprint(raw)
            cid = stable_id(name.lower()[:12], d["source_dataset"], d["source_revision"],
                            d["original_source_id"], d.get("page_label", "p1"))
            if cid in seen_ids:
                raise ValueError("canonical id collision " + cid)
            seen_ids.add(cid)
            rel = f"images/{cid}.{it['image_ext']}"
            (out / rel).write_bytes(raw)
            ann_types, prov = {}, {}
            ocr, kie, qas = it.get("ocr"), it.get("kie"), it.get("qa") or []
            texts = []
            if ocr and ocr.get("regions"):
                ann_types["ocr_regions"] = "available"; prov["ocr_regions"] = "source_native"
                ocr_rows.append({"canonical_document_id": cid, "regions": ocr["regions"], "raw_sha256": None,
                                 "coordinate_space": "pixel_original_image",
                                 **({"transcript": ocr["transcript"]} if ocr.get("transcript") else {})})
                texts += [r["text_nfc"] for r in ocr["regions"]]
            else:
                ann_types["ocr_regions"] = "unavailable"
            if ocr and ocr.get("transcript"):
                ann_types["ocr_transcript"] = ocr.get("state", "available")
                prov["ocr_transcript"] = ocr.get("provenance", "source_native")
                if not ocr.get("regions"):
                    ocr_rows.append({"canonical_document_id": cid, "regions": [], "transcript": ocr["transcript"],
                                     "transcript_nfc": nfc_(ocr["transcript"]), "status": "transcript_only"})
                texts.append(ocr["transcript"])
            if kie:
                ann_types["kie"] = "available"; prov["kie"] = "source_native"
                kie_rows.append({"canonical_document_id": cid, "source_native_schema": kie["source_native_schema"],
                                 "fields": kie["fields"]})
                texts += [f["value_original"] for f in kie["fields"]]
            else:
                ann_types["kie"] = "unavailable"
            if qas:
                ann_types["vqa"] = "available"; prov["vqa"] = "source_native"
                doc_text = " ".join(texts)
                for q in qas:
                    q = dict(q, canonical_document_id=cid)
                    q.setdefault("answer_type", answer_type(q["answers_original"]))
                    if "category" not in q:
                        ev = (q.get("evidence") or {})
                        n_ev = len(ev.get("regions", [])) if ev.get("status") == "available" else None
                        c = classify_question(q["question_original"], domain=d["domain"], answerability=q["answerability"],
                                              n_evidence=n_ev, doc_text=doc_text, answers=q["answers_original"])
                        q["category"], q["category_secondary"], q["category_basis"] = c["category"], c["secondary"], c["basis"]
                    qa_rows.append(q)
                    texts += [q["question_original"]]
            else:
                ann_types["vqa"] = "unavailable"
            pii = pii_flags(texts) if texts else {}
            doc = {
                "canonical_document_id": cid, "document_family_id": d["document_family_id"],
                "page_id": cid + "-" + str(d.get("page_label", "p1")),
                "source_dataset": d["source_dataset"], "source_revision": d["source_revision"],
                "original_source_id": d["original_source_id"], "upstream_source_id": d.get("upstream_source_id", "UNKNOWN"),
                "original_split": d["original_split"], "domain": d["domain"], "language": d["language"],
                "language_verification": d["language_verification"], "image_path": rel,
                "image_width": fp["width"], "image_height": fp["height"], "file_sha256": fp["file_sha256"],
                "pixel_sha256": fp["pixel_sha256"],
                "perceptual_hashes": {k: fp[k] for k in ("ahash", "dhash", "phash")},
                "annotation_types": ann_types, "annotation_provenance": prov,
                "license_status": policy.get("license_status", d.get("license_status_hint", "needs_review")),
                "privacy_status": "potential_pii_flagged" if pii else "pending_review",
                "pii_regex_flags": pii, "lineage_status": "unresolved",
                "split_group_id": "pending", "review_status": "unreviewed", "role": "evaluation_candidate",
                "origin": "real", "diversity_key": d.get("diversity_key"),
                "inference_authorization": {"authorized": False, "reason": "P3 never authorizes inference"},
                "image_format": fp["format"], "file_bytes": fp["file_bytes"],
            }
            if "upstream_family" in d:
                doc["upstream_family"] = d["upstream_family"]
            docs.append(doc)
    ocr_rows, qa_rows, quarantined, collapsed = quarantine_invalid(docs, ocr_rows, qa_rows)
    docs.sort(key=lambda r: r["canonical_document_id"])
    first = {}
    for d in docs:  # one canonical record per pixel content; repeats keep provenance and annotations
        d["duplicate_of"] = first.get(d["pixel_sha256"])
        first.setdefault(d["pixel_sha256"], d["canonical_document_id"])
    # internal duplicate audit -> groups -> roles
    unlinked = Counter()
    pairs = isolation.internal_pairs(docs, verify=isolation.pixel_verifier(docs, out), stats=unlinked)
    groups = isolation.build_groups(docs, pairs)
    roles = assign_roles(docs, groups["conservative"], decisions)
    for d in docs:
        cid = d["canonical_document_id"]
        d["split_group_id"] = groups["conservative"][cid]
        d["confirmed_group_id"] = groups["confirmed"][cid]
        d["role"] = roles[cid]
    for d in docs:
        schema.validate_doc(d)
    ocr_rows.sort(key=lambda r: r["canonical_document_id"])
    kie_rows.sort(key=lambda r: r["canonical_document_id"])
    qa_rows.sort(key=lambda r: r["question_id"])
    write_jsonl(out / "documents.jsonl", docs)
    write_jsonl(out / "annotations/ocr.jsonl", ocr_rows)
    write_jsonl(out / "annotations/kie.jsonl", kie_rows)
    write_jsonl(out / "annotations/vqa.jsonl", qa_rows)
    write_jsonl(out / "annotations/quarantined.jsonl", quarantined)
    write_jsonl(out / "annotations/collapsed.jsonl", collapsed)
    write_json(out / "internal_duplicate_pairs.json", {"pairs": pairs, "relation_counts": dict(Counter(p["relation"] for p in pairs)),
                                                    "unlinked_hash_matches": dict(unlinked)})
    inv = {str(p.relative_to(out)): sha256_file(p) for p in sorted(out.rglob("*")) if p.is_file()
           and p.name != "content_inventory.json"}
    write_json(out / "content_inventory.json", {"files": inv, "tree_sha256": tree_digest(inv)})
    return {"documents": len(docs), "tree_sha256": tree_digest(inv),
            "counts": tally(docs, ocr_rows, kie_rows, qa_rows, [])}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--adapters", required=True, help="Name=raw_root[,Name=raw_root]")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--limit", type=int)
    a = ap.parse_args(argv)
    ads = [(x.split("=")[0], Path(x.split("=", 1)[1])) for x in a.adapters.split(",")]
    r = build(ads, a.out, limit=a.limit)
    print(r["documents"], r["tree_sha256"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
