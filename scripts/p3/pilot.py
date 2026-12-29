"""Task-specific populations and the real-pilot CANDIDATE manifest.

    python -m scripts.p3.pilot <build_dir> [--out DIR] [--no-screen]

Selection reads metadata, annotations and SHA-256 order only (never model output). The result is a
candidate freeze: nothing is verified, cleared, frozen or authorized for inference.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from multiprocessing import get_context
from pathlib import Path

from . import requests as R
from .common import read_json, read_jsonl, sha256_bytes, sub, write_json, write_jsonl
from .isolation import IMG_EXT, is_sealed_path
from .run_isolation import projects_root as projects_root

SEED = "p32-pilot-1"
TASKS = ("ocr", "kie", "vqa_answer_only", "vqa_grounded")
NATIVE = "source_native"
# images per source; EN charts capped on purpose, Vietnamese takes whatever is annotated
QUOTA = {"VietFinTab": 100, "VietnameseTableVQA": 100, "SROIE": 100, "MMDocBench": 180, "ChartQA": 100, "TAT-DQA": 20}
CAP_KEY = {"VietFinTab": 10}      # per issuer
CAP_FAMILY = 2                    # per original document family
CAP_GROUP = 4                     # per statistical dependency group
RESERVE = 0.25
POOL = 1.8                        # screened pool relative to quota + reserve


def load(build: Path, iso: Path) -> tuple[list[dict], dict, dict]:
    docs = read_jsonl(build / "documents.jsonl")
    overlay = read_json(iso / "lineage_overlay.json")
    ann = {k: defaultdict(list) for k in ("ocr", "kie", "vqa")}
    for k in ann:
        for r in read_jsonl(build / "annotations" / f"{k}.jsonl"):
            ann[k][r["canonical_document_id"]].append(r)
    return docs, overlay, ann


def eligibility(doc: dict, o: dict, ann: dict) -> dict:
    """{task: annotation summary} for the tasks this record supports; {} if it is not a candidate."""
    cid = doc["canonical_document_id"]
    if (o["role"] != "evaluation_candidate" or doc.get("duplicate_of") or doc["license_status"] == "blocked"
            or doc["language"] not in ("vi", "en")):
        return {}
    out = {}
    regions = [g for r in ann["ocr"].get(cid, []) for g in r.get("regions", [])]
    if regions and doc.get("annotation_provenance", {}).get("ocr_regions") == NATIVE:
        out["ocr"] = {"ocr_regions": len(regions)}
    fields = [f for r in ann["kie"].get(cid, []) for f in r.get("fields", []) if f.get("evidence_status") == NATIVE
              or doc.get("annotation_provenance", {}).get("kie") == NATIVE]
    if fields:
        out["kie"] = {"kie_fields": len(fields), "names": sorted({f["field_name"] for f in fields})}
    qa = [q for q in ann["vqa"].get(cid, []) if q["provenance"] == NATIVE]
    if qa:
        out["vqa_answer_only"] = {"qa_ids": sorted(q["question_id"] for q in qa)}
        grounded = sorted(q["question_id"] for q in qa if (q.get("evidence") or {}).get("status") == "available")
        if grounded:
            out["vqa_grounded"] = {"qa_ids": grounded}
    return out


def inventory(docs: list[dict], overlay: dict, elig: dict) -> dict:
    """Counts per task x language x source x domain."""
    cells: dict = defaultdict(lambda: {"images": 0, "families": set(), "dependency_groups": set(), "lineage_groups": set(),
                                       "ocr_regions": 0, "kie_fields": 0, "qa_pairs": 0})
    for d in docs:
        cid = d["canonical_document_id"]
        for task, info in elig.get(cid, {}).items():
            c = cells[(task, d["language"], d["source_dataset"], d["domain"])]
            c["images"] += 1
            c["families"].add(d["document_family_id"])
            c["dependency_groups"].add(overlay[cid]["split_group_id"])
            c["lineage_groups"].add(overlay[cid]["lineage_group_id"])
            c["ocr_regions"] += info.get("ocr_regions", 0)
            c["kie_fields"] += info.get("kie_fields", 0)
            c["qa_pairs"] += len(info.get("qa_ids", []))
    return [dict(zip(("task", "language", "source", "domain"), k),
                 **{n: (len(v) if isinstance(v, set) else v) for n, v in c.items()},
                 verified_annotations=0) for k, c in sorted(cells.items())]


def _key(d: dict) -> str:
    return sha256_bytes((SEED + "|" + d["canonical_document_id"]).encode())


def pick(docs: list[dict], overlay: dict, limits: dict) -> list[dict]:
    """Deterministic capped selection, round-robin over diversity keys within each source."""
    out = []
    for source, limit in sorted(limits.items()):
        bykey = defaultdict(list)
        for d in sorted((d for d in docs if d["source_dataset"] == source), key=_key):
            bykey[d.get("diversity_key") or d["document_family_id"]].append(d)
        order = sorted(bykey, key=lambda k: sha256_bytes((SEED + "|" + k).encode()))
        keys, fams, groups, n = Counter(), Counter(), Counter(), 0
        while n < limit and any(bykey.values()):
            for k in order:
                while bykey[k] and n < limit:
                    d = bykey[k].pop(0)
                    g = overlay[d["canonical_document_id"]]["split_group_id"]
                    if (keys[k] >= CAP_KEY.get(source, 10**9) or fams[d["document_family_id"]] >= CAP_FAMILY
                            or groups[g] >= CAP_GROUP):
                        continue
                    keys[k] += 1
                    fams[d["document_family_id"]] += 1
                    groups[g] += 1
                    out.append(d)
                    n += 1
                    break
    return out


def reference_images() -> tuple[list[str], dict]:
    cfg = read_json(Path("data/p3/reference_inventories.json"))
    sealed = [(projects_root() / s).resolve() for s in cfg["sealed_never_opened"]]
    seen, labels = set(), {}
    for label, spec in cfg["references"].items():
        if spec.get("internal"):
            continue
        for d in (projects_root() / x for x in spec["dirs"]):
            if not d.is_dir() or is_sealed_path(d) or any(d.resolve().is_relative_to(s) for s in sealed):
                continue
            for p in sorted(d.rglob("*")):
                if p.is_symlink() or not p.is_file() or p.suffix.lower() not in IMG_EXT or is_sealed_path(p.relative_to(d)):
                    continue
                h = sha256_bytes(p.read_bytes())
                if h not in seen:
                    seen.add(h)
                    labels[str(p)] = label
    return sorted(labels), labels


_INDEX = None


def _query(path: str):
    try:
        return _INDEX.query(path)
    except OSError:
        return None  # unreadable image: treated as unscreened, never as clear


def positive_control(index, probes: int = 40) -> dict:
    """Altered copies of indexed reference images must be found again, or an empty screen means nothing."""
    from PIL import Image, ImageOps
    step = max(1, len(index.paths) // probes)
    found = Counter()
    chosen = index.paths[::step][:probes]
    for p in chosen:
        with Image.open(p) as f:
            im = f.convert("RGB")
        w, h = im.size
        crop = im.crop((int(w * .1), int(h * .1), int(w * .9), int(h * .9)))
        for name, alt in (("crop_64pct", crop), ("padded_15pct", ImageOps.expand(im, int(max(w, h) * .15), fill="white"))):
            found[name] += any(x["reference"] == p for x in index.query(alt))
    return {"probes_each": len(chosen), "found": dict(found)}


def screen(paths: list[str], workers: int = 4) -> tuple[list, int, dict]:
    global _INDEX
    from . import geomatch
    refs, labels = reference_images()
    _INDEX = geomatch.Index(refs)
    with get_context("fork").Pool(workers) as pool:
        hits = list(pool.imap(_query, paths, chunksize=4))
    control = positive_control(_INDEX)
    return ([None if h is None else [dict(x, reference_label=labels[x["reference"]]) for x in h] for h in hits],
            len(_INDEX.paths), control)


def build_pilot(build: Path, iso: Path, out: Path, *, do_screen: bool = True) -> dict:
    docs, overlay, ann = load(build, iso)
    elig = {d["canonical_document_id"]: e for d in docs if (e := eligibility(d, overlay[d["canonical_document_id"]], ann))}
    write_json(out / "task_inventory.json", inventory(docs, overlay, elig))
    for task in TASKS:
        write_jsonl(out / f"task_{task}.jsonl", [{"canonical_document_id": d["canonical_document_id"], "language": d["language"],
                    "source": d["source_dataset"], "domain": d["domain"], **{k: v for k, v in elig[d["canonical_document_id"]][task].items()}}
                    for d in docs if task in elig.get(d["canonical_document_id"], {})])
    eligible = [d for d in docs if d["canonical_document_id"] in elig]
    wide = {s: int(n * (1 + RESERVE) * POOL) for s, n in QUOTA.items()}
    pool = pick(eligible, overlay, wide)
    suspects, refs_indexed, control = {}, 0, None
    if do_screen:
        hits, refs_indexed, control = screen([str(build / d["image_path"]) for d in pool])
        suspects = {d["canonical_document_id"]: h for d, h in zip(pool, hits) if h is None or h}
    clean = [d for d in pool if d["canonical_document_id"] not in suspects]
    selected = pick(clean, overlay, QUOTA)
    chosen = {d["canonical_document_id"] for d in selected}
    reserve = pick([d for d in clean if d["canonical_document_id"] not in chosen], overlay,
                   {s: int(n * RESERVE) for s, n in QUOTA.items()})
    qa = {q["question_id"]: q for rows in ann["vqa"].values() for q in rows}
    manifest, reqs, sources = [], [], {}
    for role, rows in (("selected", selected), ("reserve", reserve)):
        for d in rows:
            cid, o = d["canonical_document_id"], overlay[d["canonical_document_id"]]
            manifest.append({"canonical_document_id": cid, "selection": role, "freeze_state": "candidate",
                             "source": d["source_dataset"], "source_revision": d["source_revision"], "language": d["language"],
                             "domain": d["domain"], "image_path": d["image_path"], "file_sha256": d["file_sha256"],
                             "pixel_sha256": d["pixel_sha256"], "document_family_id": d["document_family_id"],
                             "dependency_group_id": o["split_group_id"], "lineage_group_id": o["lineage_group_id"],
                             "evidence_level": o["evidence_level"], "license_status": d["license_status"],
                             "privacy_status": d["privacy_status"], "tasks": elig[cid], "human_verified": False,
                             "inference_authorized": False})
            if role != "selected":
                continue
            lang = d["language"]

            def add(task, suffix, gold, **kw):
                rid = f"p32-{sha256_bytes((cid + task + suffix).encode())[:16]}"
                reqs.append(R.build_request(rid, d["image_path"], task, lang, **kw))
                sources[rid] = {"task": task, "language": lang, "gold_strings": gold, **kw}

            if "ocr" in elig[cid]:
                add("ocr_document", "", [g["text_nfc"] for r in ann["ocr"][cid] for g in r["regions"]])
            if "kie" in elig[cid]:
                add("kie_standard", "", [f["value_original"] for r in ann["kie"][cid] for f in r["fields"]],
                    fields=elig[cid]["kie"]["names"])
            for qid in elig[cid].get("vqa_answer_only", {}).get("qa_ids", []):
                q = qa[qid]
                add("vqa_answer_only", qid, [str(a) for a in q["answers_original"]], question=q["question_original"])
                if qid in elig[cid].get("vqa_grounded", {}).get("qa_ids", []):
                    add("vqa_grounded", qid, [str(a) for a in q["answers_original"]], question=q["question_original"])
    errors = R.check_requests(reqs, sources)
    write_jsonl(out / "manifest.jsonl", manifest)
    write_jsonl(out / "requests.jsonl", reqs)
    write_jsonl(out / "excluded_suspects.jsonl", [{"canonical_document_id": c, "reason": "unscreened" if h is None else "geometric_match",
                                                   "matches": h} for c, h in sorted(suspects.items())])
    queue = []
    for m in manifest:
        if m["selection"] == "selected":
            need = ["annotation_spot_check", "language_check"]
            if m["privacy_status"] != "no_pii_verified":
                need.append("privacy_review")
            if m["license_status"] == "needs_review":
                need.append("licence_decision")
            if m["evidence_level"] != "L0":
                need.append("weak_similarity_glance")
            queue.append({"canonical_document_id": m["canonical_document_id"], "needs": need,
                          "priority": 1 if m["privacy_status"] == "potential_pii_flagged" else 2})
    write_jsonl(out / "review_queue.jsonl", sorted(queue, key=lambda r: (r["priority"], r["canonical_document_id"])))
    sel = [m for m in manifest if m["selection"] == "selected"]
    share = lambda f: (Counter(f(m) for m in sel).most_common(1) or [(None, 0)])[0]
    bykey = {d["canonical_document_id"]: d.get("diversity_key") for d in docs}
    summary = {"state": "CANDIDATE_FREEZE_NOT_AUTHORIZED", "inference_authorized": False, "build": build.name,
               "images": len(sel), "reserve": len(manifest) - len(sel),
               "families": len({m["document_family_id"] for m in sel}),
               "dependency_groups": len({m["dependency_group_id"] for m in sel}),
               "qa_pairs": sum(len(m["tasks"].get("vqa_answer_only", {}).get("qa_ids", [])) for m in sel),
               "grounded_qa_pairs": sum(len(m["tasks"].get("vqa_grounded", {}).get("qa_ids", [])) for m in sel),
               "ocr_regions": sum(m["tasks"].get("ocr", {}).get("ocr_regions", 0) for m in sel),
               "kie_fields": sum(m["tasks"].get("kie", {}).get("kie_fields", 0) for m in sel),
               "images_by_task": {t: sum(t in m["tasks"] for m in sel) for t in TASKS},
               "by_language": dict(Counter(m["language"] for m in sel)), "by_source": dict(Counter(m["source"] for m in sel)),
               "by_domain": dict(Counter(m["domain"] for m in sel)), "by_licence": dict(Counter(m["license_status"] for m in sel)),
               "by_privacy": dict(Counter(m["privacy_status"] for m in sel)),
               "by_evidence_level": dict(Counter(m["evidence_level"] for m in sel)),
               "largest_source_share": share(lambda m: m["source"]),
               "largest_template_or_issuer_count": share(lambda m: bykey[m["canonical_document_id"]])[1],
               "screened_pool": len(pool), "geometric_suspects_excluded": len(suspects), "reference_images_indexed": refs_indexed,
               "screen_positive_control": control,
               "screened": do_screen, "requests": len(reqs), "request_errors": errors[:20], "human_verified_annotations": 0}
    write_json(out / "summary.json", summary)
    return summary


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("build", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--no-screen", action="store_true")
    a = ap.parse_args(argv)
    out = a.out or sub("reports").parent / "pilot" / f"v0.1-{a.build.name}"
    out.mkdir(parents=True, exist_ok=True)
    s = build_pilot(a.build, sub("isolation") / a.build.name, out, do_screen=not a.no_screen)
    print(json.dumps(s, ensure_ascii=False))
    return 1 if s["request_errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
