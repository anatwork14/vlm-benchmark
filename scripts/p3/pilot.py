"""Task-specific populations and the real-pilot CANDIDATE manifest.

    python -m scripts.p3.pilot <build_dir> [--out DIR]
Overlap status comes from ``python -m scripts.p3.screen population <build_dir>``: a record without a "distinct"
result is not selected.

Selection reads metadata, annotations and SHA-256 order only (never model output). The result is a
candidate freeze: nothing is verified, cleared, frozen or authorized for inference.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from . import annotation_qa as Q
from . import overlap
from . import requests as R
from .common import read_json, read_jsonl, sha256_bytes, sub, write_json, write_jsonl
from .isolation import IMG_EXT, is_sealed_path
from .run_isolation import projects_root as projects_root

SEED = "p33-pilot-1"
TASKS = ("ocr", "kie", "vqa_answer_only", "vqa_grounded")
NATIVE = "source_native"
# PI target (P3.3): instances per language x task. An OCR or KIE instance is one image; a VQA instance is one QA
# pair, used in ONE of the two VQA tracks only.
TARGET = {(lang, task): n for lang in ("en", "vi")
          for task, n in (("vqa_grounded", 150), ("vqa_answer_only", 300), ("kie", 150), ("ocr", 150))}
SOURCE_CAP = {"ChartQA": 150}     # instances; keeps EN VQA from being mostly charts
CAP_KEY = {"VietFinTab": 15}      # images per issuer
CAP_FAMILY = 2                    # images per original document family
CAP_GROUP = 4                     # images per statistical dependency group
CAP_QA = 4                        # QA pairs per image
RESERVE = 0.25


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


def drop_failed(doc: dict, tasks: dict, ann: dict) -> dict:
    """Remove items failing a hard annotation contract check (see annotation_qa)."""
    cid, out = doc["canonical_document_id"], dict(tasks)
    for source, task in Q.UNUSABLE:
        if doc.get("source_dataset") == source:
            out.pop(task, None)
    if "ocr" in out and any(Q.hard(Q.ocr_errors(r, doc)) for r in ann["ocr"].get(cid, []) if r.get("regions")):
        del out["ocr"]
    if "kie" in out and any(Q.hard(Q.field_errors(f, doc)) for r in ann["kie"].get(cid, []) for f in r.get("fields", [])):
        del out["kie"]
    for task, grounded in (("vqa_answer_only", False), ("vqa_grounded", True)):
        if task not in out:
            continue
        qa = {q["question_id"]: q for q in ann["vqa"].get(cid, [])}
        ids = [i for i in out[task]["qa_ids"] if not Q.hard(Q.qa_errors(qa[i], doc, grounded))]
        if ids:
            out[task] = {"qa_ids": ids}
        else:
            del out[task]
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


def _order(docs: list[dict]) -> list[dict]:
    """Deterministic order, round-robin over source then diversity key."""
    bykey = defaultdict(list)
    for d in sorted(docs, key=_key):
        bykey[(d["source_dataset"], d.get("diversity_key") or d["document_family_id"])].append(d)
    ranked = sorted(bykey, key=lambda k: sha256_bytes(f"{SEED}|{k[0]}|{k[1]}".encode()))
    sources = defaultdict(list)
    for k in ranked:
        sources[k[0]].append(bykey[k])
    lanes = {}
    for s, keys in sources.items():
        lane = []
        while any(keys):
            lane += [k.pop(0) for k in keys if k]
        lanes[s] = lane
    out = []
    while any(lanes.values()):
        out += [lanes[s].pop(0) for s in sorted(lanes) if lanes[s]]
    return out


def pick(docs: list[dict], overlay: dict, elig: dict, targets: dict, used: set | None = None) -> list[tuple[dict, str, list]]:
    """[(document, task, qa ids)] filling each (language, task) target in the order given. Caps count images once
    across all tasks; an image may serve several tasks. ``used``: images left out (already selected)."""
    keys, fams, groups, by_source = Counter(), Counter(), Counter(), Counter()
    taken, qa_taken, out = set(), set(), []
    for (lang, task), target in targets.items():
        n = 0
        for d in _order([d for d in docs if d["language"] == lang and task in elig.get(d["canonical_document_id"], {})
                         and d["canonical_document_id"] not in (used or ())]):
            if n >= target:
                break
            cid, src = d["canonical_document_id"], d["source_dataset"]
            ids = [q for q in elig[cid][task].get("qa_ids", []) if q not in qa_taken][:CAP_QA]
            if task.startswith("vqa") and not ids:
                continue
            k, f, g = (src, d.get("diversity_key")), d["document_family_id"], overlay[cid]["split_group_id"]
            if cid not in taken and ((d.get("diversity_key") and keys[k] >= CAP_KEY.get(src, 10**9))
                                     or fams[f] >= CAP_FAMILY or groups[g] >= CAP_GROUP):
                continue
            ids = ids[:max(0, min(target - n, SOURCE_CAP.get(src, 10**9) - by_source[src]))] if ids else ids
            size = len(ids) if task.startswith("vqa") else 1
            if not size or by_source[src] + size > SOURCE_CAP.get(src, 10**9):
                continue
            if cid not in taken:
                taken.add(cid)
                keys[k] += 1
                fams[f] += 1
                groups[g] += 1
            by_source[src] += size
            qa_taken.update(ids)
            n += size
            out.append((d, task, ids))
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


def screen_status(iso: Path) -> dict:
    """{cid: status} from the v2 screen; empty if it has not run."""
    path = iso / f"{overlap.VERSION}.jsonl"
    return {r["canonical_document_id"]: r["status"] for r in read_jsonl(path)} if path.exists() else {}


def build_pilot(build: Path, iso: Path, out: Path) -> dict:
    docs, overlay, ann = load(build, iso)
    elig = {d["canonical_document_id"]: e for d in docs if (e := eligibility(d, overlay[d["canonical_document_id"]], ann))}
    checked = {d["canonical_document_id"]: drop_failed(d, elig[d["canonical_document_id"]], ann)
               for d in docs if d["canonical_document_id"] in elig}
    failed_checks = sum(checked[c] != elig[c] for c in elig)
    elig = {c: v for c, v in checked.items() if v}
    write_json(out / "task_inventory.json", inventory(docs, overlay, elig))
    for task in TASKS:
        write_jsonl(out / f"task_{task}.jsonl", [{"canonical_document_id": d["canonical_document_id"], "language": d["language"],
                    "source": d["source_dataset"], "domain": d["domain"], **{k: v for k, v in elig[d["canonical_document_id"]][task].items()}}
                    for d in docs if task in elig.get(d["canonical_document_id"], {})])
    status = screen_status(iso)
    excluded = {c: status.get(c, "unscreened") for c in elig if status.get(c) != "distinct"}
    clean = [d for d in docs if d["canonical_document_id"] in elig and d["canonical_document_id"] not in excluded]
    selected = pick(clean, overlay, elig, TARGET)
    chosen = {d["canonical_document_id"] for d, _, _ in selected}
    reserve = pick(clean, overlay, elig, {k: int(n * RESERVE) for k, n in TARGET.items()}, used=chosen)
    qa = {q["question_id"]: q for rows in ann["vqa"].values() for q in rows}
    manifest, reqs, sources = [], [], {}
    for role, picks in (("selected", selected), ("reserve", reserve)):
        per_image: dict = {}
        for d, task, ids in picks:
            info = {"qa_ids": ids} if task.startswith("vqa") else elig[d["canonical_document_id"]][task]
            per_image.setdefault(d["canonical_document_id"], (d, {}))[1][task] = info
        for cid, (d, tasks) in per_image.items():
            o = overlay[cid]
            manifest.append({"canonical_document_id": cid, "selection": role, "freeze_state": "candidate",
                             "source": d["source_dataset"], "source_revision": d["source_revision"], "language": d["language"],
                             "domain": d["domain"], "image_path": d["image_path"], "file_sha256": d["file_sha256"],
                             "pixel_sha256": d["pixel_sha256"], "document_family_id": d["document_family_id"],
                             "dependency_group_id": o["split_group_id"], "lineage_group_id": o["lineage_group_id"],
                             "evidence_level": o["evidence_level"], "overlap_status": status[cid],
                             "license_status": d["license_status"], "privacy_status": d["privacy_status"], "tasks": tasks,
                             "human_verified": False, "inference_authorized": False})
            if role != "selected":
                continue
            lang = d["language"]

            def add(task, suffix, gold, **kw):
                rid = f"p33-{sha256_bytes((cid + task + suffix).encode())[:16]}"
                reqs.append(R.build_request(rid, d["image_path"], task, lang, **kw))
                sources[rid] = {"task": task, "language": lang, "gold_strings": gold, **kw}

            if "ocr" in tasks:
                add("ocr_document", "", [g["text_nfc"] for r in ann["ocr"][cid] for g in r["regions"]])
            if "kie" in tasks:
                add("kie_standard", "", [f["value_original"] for r in ann["kie"][cid] for f in r["fields"]],
                    fields=tasks["kie"]["names"])
            for task in ("vqa_answer_only", "vqa_grounded"):
                for qid in tasks.get(task, {}).get("qa_ids", []):
                    q = qa[qid]
                    add(task, qid, [str(a) for a in q["answers_original"]], question=q["question_original"])
    errors = R.check_requests(reqs, sources)
    write_jsonl(out / "manifest.jsonl", manifest)
    write_jsonl(out / "requests.jsonl", reqs)
    write_jsonl(out / "excluded_suspects.jsonl", [{"canonical_document_id": c, "reason": r}
                                                  for c, r in sorted(excluded.items())])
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
    count = lambda m, task: len(m["tasks"][task].get("qa_ids", [])) if task.startswith("vqa") else 1
    cells = {f"{lang}:{task}": {"target": n, "instances": sum(count(m, task) for m in sel
                                                              if m["language"] == lang and task in m["tasks"])}
             for (lang, task), n in TARGET.items()}
    by_source_instances = Counter()
    for m in sel:
        by_source_instances[m["source"]] += sum(count(m, task) for task in m["tasks"])
    summary = {"state": "CANDIDATE_FREEZE_NOT_AUTHORIZED", "inference_authorized": False, "build": build.name,
               "images": len(sel), "reserve": len(manifest) - len(sel),
               "families": len({m["document_family_id"] for m in sel}),
               "dependency_groups": len({m["dependency_group_id"] for m in sel}),
               "instances": sum(c["instances"] for c in cells.values()), "cells": cells,
               "infeasible_cells": sorted(k for k, c in cells.items() if c["instances"] < c["target"]),
               "qa_pairs": sum(c["instances"] for k, c in cells.items() if ":vqa" in k),
               "instances_by_source": dict(by_source_instances),
               "ocr_regions": sum(m["tasks"].get("ocr", {}).get("ocr_regions", 0) for m in sel),
               "kie_fields": sum(m["tasks"].get("kie", {}).get("kie_fields", 0) for m in sel),
               "images_by_task": {t: sum(t in m["tasks"] for m in sel) for t in TASKS},
               "by_language": dict(Counter(m["language"] for m in sel)), "by_source": dict(Counter(m["source"] for m in sel)),
               "by_domain": dict(Counter(m["domain"] for m in sel)), "by_licence": dict(Counter(m["license_status"] for m in sel)),
               "by_privacy": dict(Counter(m["privacy_status"] for m in sel)),
               "by_evidence_level": dict(Counter(m["evidence_level"] for m in sel)),
               "largest_source_share": share(lambda m: m["source"]),
               "largest_template_or_issuer_count": share(lambda m: bykey[m["canonical_document_id"]])[1],
               "eligible_images": len(elig), "excluded_by_screen": dict(Counter(excluded.values())),
               "images_with_items_failing_contract_checks": failed_checks,
               "screen_detector": overlap.VERSION, "requests": len(reqs), "request_errors": errors[:20],
               "human_verified_annotations": 0}
    write_json(out / "summary.json", summary)
    return summary


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("build", type=Path)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    out = a.out or sub("reports").parent / "pilot" / f"v0.1-{a.build.name}"
    out.mkdir(parents=True, exist_ok=True)
    s = build_pilot(a.build, sub("isolation") / a.build.name, out)
    print(json.dumps(s, ensure_ascii=False))
    return 1 if s["request_errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
