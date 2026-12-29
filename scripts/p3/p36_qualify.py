"""P3.6: largest subset of the archived P3.5 candidate that meets every local requirement.

    python -m scripts.p3.p36_qualify [--out DIR]

The archived candidate is read only. Outputs: the proposed subset, every excluded instance with all its reasons,
counts, a human-audit sample and digests. Nothing is frozen or authorized for inference, and no record is marked
human-verified. External exclusion inventories are a separate gate: until an owner result exists for each
required reference, the externally qualified count is zero whatever the local subset holds.
"""
from __future__ import annotations

import argparse
import collections
import json
from pathlib import Path

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp

from .common import INFERENCE_AUTHORIZED, canonical_json, sha256_bytes

ARCHIVE = next(Path("private/p3/archive").glob("p3_5-*"))
WORK = Path("private/p3/p3_6")
SCREEN = WORK / "inputs/full_screen.jsonl"  # snapshot of the P3.3 population screen
CAPS = {"dependency_group": 4, "family": 2, "issuer": 15}  # P3.3 pilot selector; not relaxed
QA_PER_IMAGE = 4
TASKS = ("ocr", "kie", "vqa_answer_only", "vqa_grounded")
TARGET = {"ocr": 150, "kie": 150, "vqa_answer_only": 300, "vqa_grounded": 150}
EXTERNAL = ("BIND-Natural", "BIND-v14-eval", "SCOPE", "STARLIGHT-Bench", "STARLIGHT-TEMPO", "STARLIGHT-confirm")
AUDIT_PER_CELL = 29  # zero defects in 29 gives a one-sided 95% upper bound just under 10% for that cell
SEED = "p36-1"


def jl(path) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def dump(path: Path, rows) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.suffix == ".jsonl":
        text = "".join(canonical_json(r) + "\n" for r in rows)
    else:
        text = json.dumps(rows, ensure_ascii=False, indent=1, sort_keys=True) + "\n"
    path.write_text(text, encoding="utf-8")
    return sha256_bytes(text.encode())


def verify_archive() -> dict:
    man = json.loads((ARCHIVE / "ARCHIVE_MANIFEST.json").read_text())
    bad = [f for f, h in man["files"].items() if sha256_bytes((ARCHIVE / f).read_bytes()) != h]
    if bad:
        raise SystemExit(f"archive changed: {bad[:5]}")
    return man


def licence_key(row: dict, doc: dict) -> str:
    """Source, refined by upstream subset for compilations."""
    if row["source_dataset"] == "MMDocBench":
        return f"MMDocBench/{doc['original_source_id'].rsplit('_', 2)[0]}"
    return row["source_dataset"]


def audit_results() -> tuple[dict, dict, dict]:
    """(privacy by doc, {(doc, item id): verdict row}, control outcome)."""
    meta = json.loads((WORK / "review/meta.json").read_text())
    controls = json.loads((WORK / "review/control_key.json").read_text())
    privacy, items, seen = {}, {}, {}
    for m in meta:
        path = WORK / "review/out" / f"{m['key']}.json"
        if not path.exists():
            continue
        r = json.loads(path.read_text())
        privacy[m["doc_id"]] = r["privacy"]
        got = {x["id"]: x for x in r.get("items") or []}
        for i in m["ids"]:
            x = got.get(i) or {"id": i, "verdict": "UNVERIFIABLE", "issue": "no verdict returned"}
            c = controls.get(f"{m['doc_id']}|{i}")
            if c:
                proposed = str(x.get("proposed", ""))
                caught = x["verdict"] != "OK" and c["shown"] != proposed
                seen[f"{m['doc_id']}|{i}"] = caught
                if caught and c["true"] in proposed:  # the only fault was the planted one
                    x = {"id": i, "verdict": "OK"}
            items[(m["doc_id"], i)] = x
    adj = WORK / "audit_adjudications.json"
    if adj.exists():
        for k, v in json.loads(adj.read_text()).items():
            d, i = k.split("|", 1)
            items[(d, i)] = {"id": i, **v}
    return privacy, items, seen


def new_sources(licences: dict, have: collections.Counter) -> tuple[list[dict], list[dict], dict]:
    """Instances from the P3.6 acquisitions: same rules, and only as many as a cell lacks of its target."""
    new = WORK / "new"
    rv = new / "review"
    inv = {r["id"]: r for r in jl(new / "inventory.jsonl")}
    screen = {r["canonical_document_id"]: r["status"] for r in jl(new / "overlap.jsonl")}
    meta = json.loads((rv / "meta.json").read_text())
    controls = json.loads((rv / "control_key.json").read_text())
    held = {inv[i]["family"] for i, s in screen.items() if s != "distinct"}
    ok, stats, seen = [], collections.defaultdict(collections.Counter), {}
    for m in meta:
        r, path = inv[m["id"]], rv / "out" / f"{m['key']}.json"
        if not path.exists():
            continue
        out = json.loads(path.read_text())
        got = {x["id"]: x for x in out.get("items") or []}
        stats[r["source"]]["audited_images"] += 1
        stats[r["source"]][f"privacy_{out['privacy']['level']}"] += 1
        for i in m["ids"]:
            x = got.get(i, {"verdict": "UNVERIFIABLE"})
            c = controls.get(f"{r['id']}|{i}")
            if c:
                seen[f"{r['id']}|{i}"] = x["verdict"] != "OK" and str(x.get("proposed", "")) != c["shown"]
        for task in r["tasks"]:
            items = ["ocr"] if task == "ocr" else [i for i in m["ids"] if i.startswith("kie:")]
            verdicts = [got.get(i, {}).get("verdict", "UNVERIFIABLE") for i in items]
            stats[r["source"]][f"{task}_audited"] += 1
            stats[r["source"]][f"{task}_audit_ok"] += all(v == "OK" for v in verdicts)
            why = []
            if r["source"] not in licences:
                why.append("licence_unresolved")
            if out["privacy"]["level"] == "personal":
                why.append("privacy_personal_information")
            if screen.get(r["id"]) != "distinct":
                why.append("overlap_not_distinct_or_not_screened")
            if r["family"] in held:
                why.append("overlap_held_family")
            # a planted error sat in the shown value, so the original of that field was not audited
            if any(f"{r['id']}|{i}" in controls for i in items):
                why.append("audit_control_item")
            elif any(v != "OK" for v in verdicts):
                why.append("annotation_audit_not_ok")
            ok.append({"instance_id": f"{r['id']}|{task}", "canonical_document_id": r["id"], "task": task,
                       "language": "vi", "source_dataset": r["source"], "document_family_id": r["family"],
                       "dependency_group": r["group"], "file_sha256": r["file_sha256"],
                       "annotation_provenance": r["provenance"], "license_status": "non_commercial_research"
                       if r["source"] != "VnOfficialScans" else "public_domain_claimed", "exclusion_reasons": why})
    eligible = [r for r in ok if not r["exclusion_reasons"]]
    for source, c in stats.items():
        c["eligible_instances"] = sum(r["source_dataset"] == source for r in eligible)
    for source in sorted({r["source"] for r in inv.values()}):
        x = [r for r in inv.values() if r["source"] == source]
        stats[source].update(acquired_images=len(x), families=len({r["family"] for r in x}),
                             dependency_groups=len({r["group"] for r in x}),
                             screened=sum(r["id"] in screen for r in x),
                             overlap_distinct=sum(screen.get(r["id"]) == "distinct" for r in x))
    groups = {r["canonical_document_id"]: {"dependency_group": r["dependency_group"],
                                           "family": r["document_family_id"], "issuer": None} for r in eligible}
    keep = select(eligible, groups)
    added, room = [], {t: max(0, TARGET[t] - have[f"vi:{t}"]) for t in TASKS}
    rare = {"VnOfficialScans": 0, "HistoricalNewspaperOCR": 1, "ViFoodLabel": 2}  # scarcest sources first
    for r in sorted(eligible, key=lambda r: (rare[r["source_dataset"]],
                                             sha256_bytes(f"{SEED}|new|{r['instance_id']}".encode()))):
        if r["canonical_document_id"] in keep and room[r["task"]] > 0:
            added.append(r)
            room[r["task"]] -= 1
    report = {"per_source": {k: dict(sorted(v.items())) for k, v in sorted(stats.items())},
              "controls": {"planted": len(controls), "seen": len(seen), "caught": sum(seen.values())},
              "instances_added": len(added),
              "added_cells": dict(sorted(collections.Counter(f"vi:{r['task']}" for r in added).items()))}
    return added, ok, report


def item_ids(row: dict, kie: dict) -> list[str]:
    if row["language"] != "en":
        return []  # Vietnamese annotation review is the P3.5 record
    if row["task"] == "ocr":
        return ["ocr"]
    if row["task"] == "kie":
        return [f"kie:{f['field_name']}" for f in kie[row["canonical_document_id"]]]
    return [f"qa:{row['question_id']}"]


def select(rows: list[dict], groups: dict) -> set[str]:
    """Documents that maximise instance count under the caps (exact, deterministic)."""
    weight = collections.Counter(r["canonical_document_id"] for r in rows)
    ids = sorted(weight, key=lambda d: sha256_bytes(f"{SEED}|{d}".encode()))
    if not ids:
        return set()
    constraints = []
    for name, cap in CAPS.items():
        members = collections.defaultdict(list)
        for n, d in enumerate(ids):
            if groups[d][name] is not None:
                members[groups[d][name]].append(n)
        for key in sorted(members):
            if len(members[key]) > cap:
                a = np.zeros(len(ids))
                a[members[key]] = 1
                constraints.append(LinearConstraint(a, 0, cap))
    # instances first, then images; the hash order breaks remaining ties
    value = np.array([weight[d] * 1000 + 1 - n / (10 * len(ids) ** 2) for n, d in enumerate(ids)])
    res = milp(-value, constraints=constraints, integrality=np.ones(len(ids)), bounds=Bounds(0, 1),
               options={"mip_rel_gap": 0})
    if not res.success:
        raise SystemExit(f"selection failed: {res.message}")
    return {d for d, x in zip(ids, res.x) if x > 0.5}


def audit_sample(rows: list[dict], groups: dict) -> list[dict]:
    """Per language x task: distinct images, spread over dependency groups before any group repeats."""
    out = []
    for lang in ("en", "vi"):
        for task in TASKS:
            cell = sorted((r for r in rows if r["language"] == lang and r["task"] == task),
                          key=lambda r: sha256_bytes(f"{SEED}|audit|{r['instance_id']}".encode()))
            used_doc, per_group, picked = set(), collections.Counter(), []
            for limit in range(1, len(cell) + 1):
                for r in cell:
                    d = r["canonical_document_id"]
                    g = groups[d]["dependency_group"]
                    if len(picked) < AUDIT_PER_CELL and d not in used_doc and per_group[g] < limit:
                        picked.append(r)
                        used_doc.add(d)
                        per_group[g] += 1
                if len(picked) >= min(AUDIT_PER_CELL, len({r["canonical_document_id"] for r in cell})):
                    break
            out += [{"instance_id": r["instance_id"], "language": lang, "task": task,
                     "annotation_provenance": r["annotation_provenance"]} for r in picked]
    return out


def counts(rows: list[dict], docs: dict, groups: dict) -> dict:
    ids = {r["canonical_document_id"] for r in rows}
    c = collections.Counter
    out = {"instances": len(rows), "images": len({r["file_sha256"] for r in rows}), "documents": len(ids),
           "families": len({r["document_family_id"] for r in rows}),
           "dependency_groups": len({groups[d]["dependency_group"] for d in ids}),
           "largest_dependency_group": max(c(groups[d]["dependency_group"] for d in ids).values(), default=0),
           "largest_family": max(c(docs[d]["document_family_id"] for d in ids).values(), default=0),
           "vqa_pairs": sum(r["task"].startswith("vqa") for r in rows),
           "cells": {f"{lang}:{t}": sum(r["language"] == lang and r["task"] == t for r in rows)
                     for lang in ("en", "vi") for t in TASKS},
           "sources_instances": dict(sorted(c(r["source_dataset"] for r in rows).items())),
           "licence_status_instances": dict(sorted(c(r["license_status"] for r in rows).items())),
           "provenance_instances": dict(sorted(c(r["annotation_provenance"] for r in rows).items()))}
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=WORK / "qualified")
    a = ap.parse_args(argv)
    assert not INFERENCE_AUTHORIZED
    man = verify_archive()
    rows = jl(ARCHIVE / "bilingual_pilot.jsonl")
    docs = {d["canonical_document_id"]: d for d in jl(WORK / "inputs/documents.jsonl")}
    overlay = json.loads((WORK / "inputs/lineage_overlay.json").read_text())
    kie = {r["canonical_document_id"]: r["fields"] for r in jl(ARCHIVE / "gold/en_kie.jsonl")}
    licences = json.loads(Path("docs/p3/p3_6_licence_decisions.json").read_text())
    privacy, items, controls = audit_results()

    # dependency groups: split group, further merged when two pages come from one source document
    parent = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for p in json.loads((WORK / "inputs/internal_pairs.json").read_text()):
        if p["relation"] == "same_source_document":
            x, y = (overlay[i]["split_group_id"] for i in p["pair"].split("|"))
            parent[find(x)] = find(y)
    groups = {d: {"dependency_group": find(overlay[d]["split_group_id"]), "family": x["document_family_id"],
                  "issuer": x.get("diversity_key") if x["source_dataset"] == "VietFinTab" else None}
              for d, x in docs.items()}

    # overlap: a document that is not distinct, or quarantined by lineage, holds its whole family
    screen = {r["canonical_document_id"]: r["status"] for r in jl(ARCHIVE / "overlap_rescreen.jsonl")}
    full = {r["canonical_document_id"]: r["status"] for r in jl(SCREEN)}
    held = {docs[d]["document_family_id"] for d, s in {**full, **screen}.items()
            if d in docs and s in ("ambiguous", "probable", "confirmed")}
    held |= {docs[d]["document_family_id"] for d, o in overlay.items() if o["role"] == "quarantine" and d in docs}

    reasons = {}
    for r in rows:
        d, why = r["canonical_document_id"], []
        lic = licences.get(licence_key(r, docs[d]))
        if not lic or any(lic[u] not in ("PERMITTED", "CONDITIONAL") for u in ("internal_research", "derived_annotations")):
            why.append("licence_unresolved")
        p = privacy.get(d)
        if p is None:
            why.append("privacy_unassessed")
        elif p["level"] == "personal":
            why.append("privacy_personal_information")
        if screen.get(d) != "distinct":
            why.append("overlap_not_distinct")
        if r["document_family_id"] in held:
            why.append("overlap_held_family")
        verdicts = [items.get((d, i), {}).get("verdict", "UNVERIFIABLE") for i in item_ids(r, kie)]
        if any(v != "OK" for v in verdicts):
            why.append("annotation_audit_" + next(v for v in verdicts if v != "OK").lower())
        reasons[r["instance_id"]] = why

    eligible = [r for r in rows if not reasons[r["instance_id"]]]
    per_image = collections.Counter()
    for r in sorted(eligible, key=lambda r: r["instance_id"]):
        if r["task"].startswith("vqa"):
            per_image[r["canonical_document_id"]] += 1
            if per_image[r["canonical_document_id"]] > QA_PER_IMAGE:
                reasons[r["instance_id"]].append("cap_qa_per_image")
    eligible = [r for r in rows if not reasons[r["instance_id"]]]
    chosen = select(eligible, groups)
    for r in eligible:
        if r["canonical_document_id"] not in chosen:
            reasons[r["instance_id"]].append("cap_group_family_or_issuer")
    subset = [r for r in rows if not reasons[r["instance_id"]]]
    excluded = [{**r, "exclusion_reasons": reasons[r["instance_id"]]} for r in rows if reasons[r["instance_id"]]]

    digests = {"proposed_subset.jsonl": dump(a.out / "proposed_subset.jsonl", subset),
               "excluded.jsonl": dump(a.out / "excluded.jsonl", excluded)}
    added, new_all, new_report = new_sources(licences, collections.Counter(f"{r['language']}:{r['task']}" for r in subset))
    digests["new_source_additions.jsonl"] = dump(a.out / "new_source_additions.jsonl", added)
    digests["new_source_records.jsonl"] = dump(a.out / "new_source_records.jsonl", new_all)
    proposed = subset + added
    all_groups = {**groups, **{r["canonical_document_id"]: {"dependency_group": r["dependency_group"]} for r in added}}
    digests["human_audit_sample.jsonl"] = dump(a.out / "human_audit_sample.jsonl", audit_sample(proposed, all_groups))
    combined = {f"{lang}:{t}": sum(r["language"] == lang and r["task"] == t for r in proposed)
                for lang in ("en", "vi") for t in TASKS}
    # what each requirement costs on its own, and what the subset would be without it
    only = collections.Counter(why[0] for why in reasons.values() if len(why) == 1)
    any_ = collections.Counter(w for why in reasons.values() for w in why)
    strict = [r for r in eligible if privacy[r["canonical_document_id"]]["level"] == "none"]
    strict_docs = select(strict, groups)
    def variant(lift) -> dict:
        ok = [r for r in rows if not [w for w in reasons[r["instance_id"]]
                                      if not w.startswith("cap_") and not lift(r, w)]]
        keep = select(ok, groups)
        return counts([r for r in ok if r["canonical_document_id"] in keep], docs, groups)

    audit_en = collections.Counter(
        (next(r["source_dataset"] for r in rows if r["canonical_document_id"] == d), i.split(":")[0], v["verdict"])
        for (d, i), v in items.items())
    summary = {
        "inference_authorized": False, "freeze_state": "not_frozen", "human_verified": 0,
        "archive": ARCHIVE.name, "population_sha256": man["population_sha256"],
        "full_candidate": counts(rows, docs, groups), "proposed_subset": counts(subset, docs, groups),
        "new_sources": new_report,
        "proposed_population": {
            "instances": len(proposed), "cells": combined,
            "images": len({r["file_sha256"] for r in proposed}),
            "documents": len({r["canonical_document_id"] for r in proposed}),
            "families": len({r["document_family_id"] for r in proposed}),
            "dependency_groups": len({all_groups[r["canonical_document_id"]]["dependency_group"] for r in proposed}),
            "largest_dependency_group": max(collections.Counter(all_groups[d]["dependency_group"] for d in {
                r["canonical_document_id"] for r in proposed}).values()),
            "vqa_pairs": sum(r["task"].startswith("vqa") for r in proposed),
            "deficit_to_target": {k: max(0, TARGET[k.split(":")[1]] - v) for k, v in combined.items()}},
        "externally_qualified_instances": 0,
        "external_inventories": {k: "NOT_RECEIVED" for k in EXTERNAL},
        "excluded_instances": len(excluded), "excluded_by_reason": dict(sorted(any_.items())),
        "excluded_by_single_reason": dict(sorted(only.items())),
        "subset_if_organisation_identifiers_also_excluded": counts(
            [r for r in strict if r["canonical_document_id"] in strict_docs], docs, groups),
        "variants": {
            "sroie_mirror_licence_accepted": variant(
                lambda r, w: r["source_dataset"] == "SROIE" and w == "licence_unresolved"),
            "personal_information_accepted_internal_only": variant(
                lambda r, w: w == "privacy_personal_information")},
        "privacy_levels_images": dict(sorted(collections.Counter(p["level"] for p in privacy.values()).items())),
        "privacy_levels_by_language_source": dict(sorted(collections.Counter(
            f"{docs[d]['source_dataset']}:{p['level']}" for d, p in privacy.items()).items())),
        "english_audit_items": {f"{s}|{k}|{v}": n for (s, k, v), n in sorted(audit_en.items())},
        "controls": {"planted": len(json.loads((WORK / 'review/control_key.json').read_text())),
                     "seen": len(controls), "caught": sum(controls.values())},
        "held_families_whole_corpus": len(held), "digests": digests,
        "input_digests": {p.name: sha256_bytes(p.read_bytes()) for p in sorted(
            [*(WORK / "inputs").iterdir(), Path("docs/p3/p3_6_licence_decisions.json"),
             WORK / "audit_adjudications.json", WORK / "new/inventory.jsonl", WORK / "new/overlap.jsonl",
             *sorted((WORK / "new/review/out").glob("*.json"))])},
        "review_digest": sha256_bytes("".join(
            (WORK / "review/out" / f"{m['key']}.json").read_text()
            for m in json.loads((WORK / "review/meta.json").read_text())).encode())}
    summary["digests"]["summary_body"] = sha256_bytes(canonical_json(summary).encode())
    dump(a.out / "summary.json", summary)
    print(json.dumps(summary, ensure_ascii=False, indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
