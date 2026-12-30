"""P3.7: the P3.6 local population plus the P3.7 recoveries, under unchanged caps.

    python -m scripts.p3.p37_qualify screen     # overlap-screen only the images the audits left in play
    python -m scripts.p3.p37_qualify screen-charts
    python -m scripts.p3.p37_qualify dedup      # compare the new images with each other
    python -m scripts.p3.p37_qualify build [--out DIR]

The P3.6 local population is read from its read-only archive. A record enters only with: a licence decision, no personal
information, a distinct overlap result, and an annotation accepted against the image. AI-corrected and AI-derived
records need a second, independent acceptance and keep that provenance. Nothing is frozen, authorised or human-verified,
and the externally qualified count stays zero until all six owner results are complete.
"""
from __future__ import annotations

import argparse
import collections
import json
from pathlib import Path

from . import p37_correct as fix
from . import overlap, p37_owner, screen
from .common import INFERENCE_AUTHORIZED, canonical_json, sha256_bytes
from .p36_qualify import (AUDIT_PER_CELL, QA_PER_IMAGE, TARGET, TASKS, audit_sample, dump, jl, licence_key,
                          select)
from .p36_newsources import words
from .pilot import reference_images

WORK = Path("private/p3/p3_7")
EN = WORK / "english"
ARCHIVE = next(Path("private/p3/archive").glob("p3_6-local-*"))
P36 = Path("private/p3/p3_6")
OVERLAY = Path("private/p3/isolation/p3-b8b76404f1/lineage_overlay.json")  # current, per the P3.3 handoff
LICENCES = ("docs/p3/p3_6_licence_decisions.json", "docs/p3/p3_7_licence_decisions.json")
SCREENS = (P36 / "new/overlap.jsonl", EN / "overlap.jsonl")
CELLS = [f"{lang}:{t}" for lang in ("en", "vi") for t in TASKS]


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def review(folder: Path, key: str) -> dict | None:
    p = folder / "out" / f"{key}.json"
    return load(p) if p.exists() else None


def verdicts(r: dict) -> dict:
    return {x["id"]: x.get("verdict") for x in r.get("items") or []}


def inventories() -> dict:
    out = {}
    for p in (P36 / "new/inventory.jsonl", EN / "inventory.jsonl", EN / "inventory_more.jsonl",
              WORK / "redacted/inventory.jsonl"):
        out.update({r["id"]: r for r in jl(p)} if p.exists() else {})
    return out


def row(rec: dict, task: str, lang: str, provenance: str, licence_status: str, suffix: str = "", **extra) -> dict:
    return {"instance_id": f"{rec['id']}|{task}{suffix}", "canonical_document_id": rec["id"], "task": task,
            "language": lang, "source_dataset": rec["source"], "document_family_id": rec["family"],
            "dependency_group": rec["group"], "file_sha256": rec["file_sha256"], "annotation_provenance": provenance,
            "license_status": licence_status, "human_verified": False, **extra}


def english_rows(inv: dict) -> tuple[list[dict], dict]:
    """(candidate rows that passed licence-independent audit, statistics)."""
    rows, stats = [], collections.defaultdict(collections.Counter)
    for folder in (EN / "review", EN / "review_more"):
        controls = load(folder / "control_key.json")
        for m in load(folder / "meta.json"):
            r, rec = review(folder, m["key"]), inv[m["id"]]
            s = stats[rec["source"]]
            s["packets"] += 1
            if r is None:
                s["unaudited"] += 1
                continue
            got, level = verdicts(r), r["privacy"]["level"]
            planted = [i for i in m["ids"] if f"{m['id']}|{i}" in controls]
            s["audited"] += 1
            s[f"privacy_{level}"] += 1
            if planted and (rec["source"] == "VRDU-AdBuy" or (level != "personal" and r.get("document", True))):
                s["controls_seen"] += len(planted)
                s["controls_caught"] += sum(got.get(i) not in (None, "OK") for i in planted)
            if rec["source"] == "HierText" and not r.get("document", True):
                s["not_a_document"] += 1
            elif level == "personal":
                s["excluded_personal"] += 1
            elif planted:
                s["excluded_control"] += 1
            elif any(got.get(i) != "OK" for i in m["ids"]):
                s["excluded_annotation"] += 1
            else:
                s["passed"] += 1
                task = "kie" if rec["source"] == "VRDU-AdBuy" else "ocr"
                rows.append(row(rec, task, "en", "publisher_human",
                                "non_commercial_research" if task == "kie" else "share_alike_research"))
    rd = WORK / "redacted"
    for m in load(rd / "meta.json"):
        r, rec = review(rd, m["key"]), inv[m["id"]]
        s = stats["VRDU-AdBuy redacted"]
        s["packets"] += 1
        if r is None:
            s["unaudited"] += 1
        elif r.get("residual_personal") is not False:
            s["excluded_residual_personal"] += 1
        elif any(verdicts(r).get(i) != "OK" for i in m["ids"]):
            s["excluded_annotation"] += 1
        elif (review(WORK / "redacted_third", m["key"]) or {}).get("residual_personal") is not False:
            s["excluded_residual_personal_third_check"] += 1
        else:
            s["passed"] += 1
            rows.append(row(rec, "kie", "en", rec["provenance"], "non_commercial_research",
                            parent_id=rec["parent_id"], parent_file_sha256=rec["parent_file_sha256"]))
    return rows, stats


def vifood_rows(inv: dict) -> tuple[list[dict], dict]:
    data, tokens, fixed = fix.audited(), words(), fix.fixed_words()
    ver, stats = WORK / "verify", collections.Counter()
    meta = {m["id"]: m for m in load(ver / "meta.json")}
    controls = load(ver / "control_key.json")
    rows = []
    for i, a in data.items():
        if a["privacy"] == "personal":
            stats["excluded_personal_images"] += 1
            continue
        rec, m = inv[i], meta.get(i)
        r = review(ver, m["key"]) if m else None
        got = verdicts(r) if r else {}
        if r:
            for k in range(len(m.get("qa", []))):
                if f"{i}|qa:{k}" in controls:
                    stats["controls_seen"] += 1
                    stats["controls_caught"] += got.get(f"qa:{k}") not in (None, "OK")
        lic = "non_commercial_research"
        first_ocr = a["items"].get("ocr", {}).get("verdict")
        if "ocr" in rec["tasks"] or i in fixed:
            if first_ocr == "OK" and "ocr" not in a["planted"]:
                rows.append(row(rec, "ocr", "vi", "publisher_human", lic))
                stats["ocr_publisher"] += 1
            elif got.get("ocr") == "OK" and m and "ocr" in m:
                rows.append(row(rec, "ocr", "vi", "ai_corrected_verified", lic,
                                content_sha256=sha256_bytes(canonical_json(fixed[i]).encode())))
                stats["ocr_corrected"] += 1
        if "kie" in rec["tasks"]:
            if fix.publisher_kie_ok(a):
                rows.append(row(rec, "kie", "vi", "publisher_human", lic))
                stats["kie_publisher"] += 1
            elif m and "kie" in m and all(got.get(f"kie:{f}") == "OK" for f in m["kie"]):
                rows.append(row(rec, "kie", "vi", "ai_corrected_verified", lic,
                                content_sha256=sha256_bytes(canonical_json(m["kie"]).encode())))
                stats["kie_corrected"] += 1
        for k, q in enumerate(m.get("qa", []) if m else []):
            if got.get(f"qa:{k}") == "OK" and f"{i}|qa:{k}" not in controls:
                rows.append(row(rec, q["task"], "vi", "ai_derived_verified", lic, suffix=f"|{q['field']}",
                                question=q["question"], answer=q["answer"], evidence_pct=q["evidence_pct"]))
                stats[f"{q['task']}_derived"] += 1
    return rows, stats


def chart_rows() -> tuple[list[dict], dict]:
    """English VQA recovered by redaction: the question must pass the second review and no personal item may remain."""
    v1, stats, rows = WORK / "derivatives/v1", collections.Counter(), []
    excluded = {r["instance_id"]: r for r in jl(P36 / "qualified/excluded.jsonl")}
    screened = {r["canonical_document_id"]: r["status"] for r in jl(v1 / "overlap.jsonl")}
    for d in jl(v1 / "inventory.jsonl"):
        r = review(v1, d["key"])
        stats["derivatives"] += 1
        if r is None or r.get("residual_personal") is not False:
            stats["excluded_residual_or_unreviewed"] += 1
        elif screened.get(d["id"]) != "distinct":
            stats["excluded_overlap_not_distinct"] += 1
        else:
            got = verdicts(r)
            for iid, qid in zip(d["instances"], d["ids"]):
                old = excluded[iid]
                if old["question_id"] != qid:
                    raise SystemExit(f"question order changed for {d['key']}")
                if got.get(qid) != "OK":
                    stats["excluded_question"] += 1
                    continue
                keep = {k: v for k, v in old.items() if k not in ("exclusion_reasons", "image_path")}
                rows.append({**keep, "instance_id": f"{iid}|r1", "canonical_document_id": d["id"],
                             "parent_id": d["parent_id"], "parent_file_sha256": old["file_sha256"],
                             "file_sha256": d["file_sha256"],
                             "annotation_provenance": f"{old['annotation_provenance']}_ai_redacted"})
                stats["instances_passed"] += 1
    return rows, stats


def base_rows() -> tuple[list[dict], dict, str]:
    man = load(ARCHIVE / "ARCHIVE_MANIFEST.json")
    bad = [f for f, h in man["files"].items() if sha256_bytes((ARCHIVE / f).read_bytes()) != h]
    if bad:
        raise SystemExit(f"archive changed: {bad[:5]}")
    rows = jl(ARCHIVE / "proposed_subset.jsonl") + jl(ARCHIVE / "new_source_additions.jsonl")
    docs = {d["canonical_document_id"]: d for d in jl(P36 / "inputs/documents.jsonl")}
    return rows, docs, sha256_bytes((ARCHIVE / "ARCHIVE_MANIFEST.json").read_bytes())


def dependency_groups(rows: list[dict], docs: dict, overlay: dict) -> dict:
    parent = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for p in load(P36 / "inputs/internal_pairs.json"):
        if p["relation"] == "same_source_document":
            x, y = (overlay[i]["split_group_id"] for i in p["pair"].split("|"))
            parent[find(x)] = find(y)
    out = {}
    for r in rows:
        d = r["canonical_document_id"]
        src = r.get("parent_id") if r.get("parent_id") in docs else d
        if src in docs:
            x = docs[src]
            out[d] = {"dependency_group": find(overlay[src]["split_group_id"]), "family": x["document_family_id"],
                      "issuer": x.get("diversity_key") if x["source_dataset"] == "VietFinTab" else None}
        else:
            out[d] = {"dependency_group": r["dependency_group"], "family": r["document_family_id"], "issuer": None}
    return out


def capped(rows: list[dict], groups: dict) -> list[dict]:
    per, ok = collections.Counter(), []
    for r in sorted(rows, key=lambda r: r["instance_id"]):
        if r["task"].startswith("vqa"):
            per[r["canonical_document_id"]] += 1
            if per[r["canonical_document_id"]] > QA_PER_IMAGE:
                continue
        ok.append(r)
    keep = select(ok, groups)
    return [r for r in ok if r["canonical_document_id"] in keep]


def cells(rows: list[dict]) -> dict:
    c = collections.Counter(f"{r['language']}:{r['task']}" for r in rows)
    return {k: c[k] for k in CELLS}


def describe(rows: list[dict], groups: dict) -> dict:
    ids = {r["canonical_document_id"] for r in rows}
    per_group = collections.Counter(groups[d]["dependency_group"] for d in ids)
    c = collections.Counter
    return {"instances": len(rows), "cells": cells(rows), "images": len({r["file_sha256"] for r in rows}),
            "documents": len(ids), "families": len({r["document_family_id"] for r in rows}),
            "dependency_groups": len(per_group), "largest_dependency_group": max(per_group.values(), default=0),
            "sources": dict(sorted(c(r["source_dataset"] for r in rows).items())),
            "provenance": dict(sorted(c(r["annotation_provenance"] for r in rows).items())),
            "licence_status": dict(sorted(c(r["license_status"] for r in rows).items()))}


def balanced(rows: list[dict]) -> list[dict]:
    """The same number in all eight cells: as many as the smallest cell holds."""
    n = min(cells(rows).values())
    out = []
    for key in CELLS:
        cell = sorted((r for r in rows if f"{r['language']}:{r['task']}" == key),
                      key=lambda r: sha256_bytes(f"p37-balanced|{r['instance_id']}".encode()))
        out += cell[:n]
    return out


def public_ok(r: dict, docs: dict, licences: dict, charts: dict) -> bool:
    """Images could accompany a public release: a recorded right to redistribute them, chart by chart for ChartQA."""
    d = r.get("parent_id") if r.get("parent_id") in docs else r["canonical_document_id"]
    key = licence_key(r, docs[d]) if d in docs else r["source_dataset"]
    if key in ("ChartQA", "MMDocBench/ChartQA"):
        return charts.get(d) in ("Pew", "OWID", "OECD")
    return licences.get(key, {}).get("redistribute_images") in ("PERMITTED", "CONDITIONAL")


def cmd_screen() -> None:
    inv = inventories()
    rows = english_rows(inv)[0]
    want = {r["canonical_document_id"] for r in rows} | {r["parent_id"] for r in rows if "parent_id" in r}
    refs, _ = reference_images()
    refs = sorted(set(refs) | {str(p) for p in (ARCHIVE.parent.glob("p3_5-*/images/*"))})
    print(json.dumps(screen.run(refs, [(i, inv[i]["path"]) for i in sorted(want)], EN / "overlap.jsonl", workers=4)))


def cmd_screen_charts() -> None:
    """Against the authorised references only: the archived candidate holds the derivatives' own parents."""
    v1 = WORK / "derivatives/v1"
    refs, _ = reference_images()
    print(json.dumps(screen.run(sorted(refs), [(d["id"], d["path"]) for d in jl(v1 / "inventory.jsonl")],
                                v1 / "overlap.jsonl", workers=4)))


def cmd_dedup() -> None:
    """Every P3.7 image (and the ViFoodLabel images already in the P3.6 population) against every other one."""
    inv = inventories()
    rows = english_rows(inv)[0] + vifood_rows(inv)[0] + base_rows()[0]
    ids = sorted({r["canonical_document_id"] for r in rows if r["canonical_document_id"] in inv})
    paths = [inv[i]["path"] for i in ids]
    index, limits, pairs = overlap.Index(paths, workers=4), overlap.load_thresholds(), []
    for i, path in zip(ids, index.paths):
        fp = overlap.image_fingerprint(Path(path).read_bytes())
        res = index.screen(Path(path).read_bytes(), file_sha=fp["file_sha256"], pixel_sha=fp["pixel_sha256"])
        for h in overlap.decide(res, limits)[1]:
            other = ids[h["index"]]
            if other != i:
                pairs.append({"a": min(i, other), "b": max(i, other), "decision": h["decision"], "exact": h["exact"]})
    unique = {(p["a"], p["b"]): p for p in pairs}
    dump(WORK / "internal_pairs.jsonl", [unique[k] for k in sorted(unique)])
    print(len(ids), "images;", len(unique), "pairs;", collections.Counter(p["decision"] for p in unique.values()),
          "unreadable", len(index.unreadable))


def one_per_image(rows: list[dict], pairs: list[dict], fixed: set[str]) -> list[dict]:
    """Keep one document of each set of linked images; documents already in the base population take precedence."""
    parent = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for p in pairs:
        parent[find(p["a"])] = find(p["b"])
    best = {}
    for d in sorted({r["canonical_document_id"] for r in rows}, key=lambda d: (d not in fixed, d)):
        best.setdefault(find(d), d)
    return [r for r in rows if best[find(r["canonical_document_id"])] == r["canonical_document_id"]]


def cmd_build(out: Path) -> None:
    assert not INFERENCE_AUTHORIZED
    inv = inventories()
    base, docs, archive_sha = base_rows()
    overlay = load(OVERLAY)
    licences = {}
    for p in LICENCES:
        licences.update(load(Path(p)))
    status = {r["canonical_document_id"]: r["status"] for p in SCREENS for r in jl(p)}
    en, en_stats = english_rows(inv)
    vi, vi_stats = vifood_rows(inv)
    have = {(r["canonical_document_id"], r["task"]) for r in base}
    excluded = collections.Counter()
    new = []
    for r in en + [r for r in vi if (r["canonical_document_id"], r["task"]) not in have]:
        d, lic = r["canonical_document_id"], licences.get(r["source_dataset"])
        screened = [d] + ([r["parent_id"]] if "parent_id" in r else [])
        if not lic or lic["internal_research"] not in ("PERMITTED", "CONDITIONAL"):
            excluded["licence_unresolved"] += 1
        elif any(status.get(x) != "distinct" for x in screened):
            excluded["overlap_not_distinct_or_not_screened"] += 1
        else:
            new.append(r)
    held = {docs[d]["document_family_id"] for d, o in overlay.items() if o["role"] == "quarantine" and d in docs}
    kept_base = [r for r in base if r["document_family_id"] not in held]
    excluded["base_family_quarantined_by_current_overlay"] = len(base) - len(kept_base)
    charts_new, chart_stats = chart_rows()
    new += charts_new
    pairs = jl(WORK / "internal_pairs.jsonl")
    before = len(kept_base + new)
    rows = one_per_image(kept_base + new, pairs, {r["canonical_document_id"] for r in kept_base})
    excluded["linked_to_another_new_or_base_image"] = before - len(rows)
    kept = {r["instance_id"] for r in rows}
    kept_base, new = [r for r in kept_base if r["instance_id"] in kept], [r for r in new if r["instance_id"] in kept]
    groups = dependency_groups(rows, docs, overlay)
    local = capped(rows, groups)
    excluded["cap_qa_group_family_or_issuer"] = len(rows) - len(local)
    charts = {r["id"]: r["publisher"] for r in jl(WORK / "charts/evidence.jsonl")}
    publisher_only = capped(kept_base + [r for r in new if r["annotation_provenance"] == "publisher_human"], groups)
    variants = {
        "without_ai_corrected_derived_or_redacted_additions": publisher_only,
        "without_VRDU_(licence_awaits_PI)": capped([r for r in rows if r["source_dataset"] != "VRDU-AdBuy"], groups),
        "images_redistributable": capped([r for r in rows if public_ok(r, docs, licences, charts)], groups),
        "balanced": balanced(local)}
    owner = p37_owner.RESULTS
    received = {k: "NOT_RECEIVED" for k in p37_owner.PROJECTS}
    if owner.exists() and any(owner.rglob("*")):
        received = {k: "PRESENT_RUN_p37_owner_verify" for k in p37_owner.PROJECTS}
    additions = [r for r in local if r["instance_id"] not in {b["instance_id"] for b in base}]
    digests = {"local_population.jsonl": dump(out / "local_population.jsonl", local),
               "additions.jsonl": dump(out / "additions.jsonl", additions),
               "balanced.jsonl": dump(out / "balanced.jsonl", variants["balanced"]),
               "audit_sample_additions.jsonl": dump(out / "audit_sample_additions.jsonl",
                                                    audit_sample(additions, groups))}
    review_files = sorted(p for d in (EN / "review", EN / "review_more", WORK / "redacted", WORK / "verify",
                                      WORK / "vifood", WORK / "ocr_fix", WORK / "redacted_third",
                                      WORK / "derivatives", WORK / "derivatives/v1") for p in (d / "out").glob("*.json"))
    summary = {
        "inference_authorized": False, "freeze_state": "not_frozen", "human_verified": 0,
        "human_audit": "HUMAN_REVIEW_PENDING", "base_archive": ARCHIVE.name, "base_manifest_sha256": archive_sha,
        "local_population": describe(local, groups), "additions": describe(additions, groups),
        "deficit_to_target": {k: max(0, TARGET[k.split(":")[1]] - v) for k, v in cells(local).items()},
        "variants": {k: describe(v, groups) for k, v in variants.items()},
        "externally_qualified_instances": 0, "external_inventories": received,
        "excluded": dict(excluded),
        "english_audit": {k: dict(sorted(v.items())) for k, v in sorted(en_stats.items())},
        "vifood": dict(sorted(vi_stats.items())), "chart_redaction": dict(sorted(chart_stats.items())), "audit_per_cell": AUDIT_PER_CELL,
        "input_digests": {str(p): sha256_bytes(p.read_bytes()) for p in (
            OVERLAY, *map(Path, LICENCES), *SCREENS, EN / "inventory.jsonl", EN / "inventory_more.jsonl",
            WORK / "redacted/inventory.jsonl", WORK / "charts/evidence.jsonl", WORK / "internal_pairs.jsonl", WORK / "derivatives/v1/inventory.jsonl",
            WORK / "derivatives/v1/overlap.jsonl")},
        "review_outputs": {"files": len(review_files), "sha256": sha256_bytes(
            "".join(f"{p}:{sha256_bytes(p.read_bytes())}\n" for p in review_files).encode())},
        "digests": digests}
    summary["digests"]["summary_body"] = sha256_bytes(canonical_json(summary).encode())
    dump(out / "summary.json", summary)
    print(json.dumps(summary, ensure_ascii=False, indent=1, sort_keys=True))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("screen", "screen-charts", "dedup", "build"))
    ap.add_argument("--out", type=Path, default=WORK / "qualified")
    a = ap.parse_args(argv)
    if a.command == "build":
        cmd_build(a.out)
    else:
        {"screen": cmd_screen, "screen-charts": cmd_screen_charts, "dedup": cmd_dedup}[a.command]()


if __name__ == "__main__":
    main()
