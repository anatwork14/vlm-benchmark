"""Stage-by-stage accounting, attrition, P1 and weak-similarity dispositions.

    python -m scripts.p3.accounting <build> [--previous <old build>]

Item ledgers stay private; the Markdown output holds counts only.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from pathlib import Path

from .common import atomic_write_text, read_json, read_jsonl, sub, write_json, write_jsonl

TARGET = {"images": 6000, "vi_images": 3000, "en_images": 3000, "native_qa": 30000}
# sequential funnel; an image's primary exclusion reason is the first stage it fails
STAGES = ("decoded", "eligible_publisher_split", "annotation_ready", "internal_dedup",
          "external_isolation", "language_in_scope", "candidate", "verified", "cleared", "frozen")
QA_KINDS = {"source_native": "native", "machine_candidate_unverified": "machine_unverified",
            "newly_authored_human": "human_authored", "machine_candidate_human_verified": "machine_verified"}


def load(build: Path):
    iso = sub("isolation") / build.name
    docs = read_jsonl(build / "documents.jsonl")
    ov = read_json(iso / "lineage_overlay.json")
    for d in docs:
        d.update(ov[d["canonical_document_id"]])
    ann = lambda n: read_jsonl(build / "annotations" / n) if (build / "annotations" / n).exists() else []
    qa = defaultdict(list)
    for q in ann("vqa.jsonl"):
        qa[q["canonical_document_id"]].append(q)
    return docs, qa, ann, iso


def flags(docs: list[dict], qa: dict) -> dict:
    """All exclusion flags per image (overlapping)."""
    splits = defaultdict(set)
    for d in docs:
        splits[d["document_family_id"]].add(d["original_split"])
    out = {}
    for d in docs:
        cid, f = d["canonical_document_id"], {}
        if d["original_split"] == "train" or len(splits[d["document_family_id"]]) > 1 \
                or d.get("upstream_family") == "DocVQA" or d["role"] == "development":
            f["eligible_publisher_split"] = "publisher_train_split_conflict_or_reserved"
        ann = d["annotation_types"]
        if not (ann.get("ocr_regions") == "available" or ann.get("ocr_transcript") == "available"
                or ann.get("kie") == "available" or any(q["provenance"] == "source_native" for q in qa.get(cid, []))):
            f["annotation_ready"] = "no_source_native_annotation"
        if d.get("duplicate_of"):
            f["internal_dedup"] = "pixel_duplicate_of_another_record"
        if d["lineage_status"] in ("cross_project_hold", "quarantined"):
            f["external_isolation"] = "external_exact_or_shared_source" if d["lineage_status"] == "quarantined" \
                else "external_pending_adjudication"
        if d["language"] not in ("vi", "en"):
            f["language_in_scope"] = "language_not_vi_en"
        if d["role"] != "evaluation_candidate":
            f["candidate"] = "role_" + d["role"]
        if d["language_verification"] != "human_verified" or d["lineage_status"] != "cross_project_clear":
            f["verified"] = "language_or_lineage_not_verified"
        f["cleared"] = "no_release_approval"
        f["frozen"] = "not_frozen"
        out[cid] = f
    return out


def stage_table(docs, qa, fl) -> dict:
    out, alive = {}, list(docs)
    for stage in STAGES:
        if stage != "decoded":
            alive = [d for d in alive if stage not in fl[d["canonical_document_id"]]]
        lang = Counter(d["language"] for d in alive)
        kinds = Counter(QA_KINDS[q["provenance"]] for d in alive for q in qa.get(d["canonical_document_id"], []))
        out[stage] = {"images": len(alive), "vi_images": lang["vi"], "en_images": lang["en"],
                      "other_language_images": lang["other"] + lang["unknown"],
                      "document_families": len({d["document_family_id"] for d in alive}),
                      "split_groups": len({d["split_group_id"] for d in alive}),
                      "qa": {k: kinds[k] for k in QA_KINDS.values()}}
        out[stage]["deficit"] = {"vi_en_images": max(0, TARGET["images"] - lang["vi"] - lang["en"]),
                                 "vi_images": max(0, TARGET["vi_images"] - lang["vi"]),
                                 "en_images": max(0, TARGET["en_images"] - lang["en"]),
                                 "native_qa": max(0, TARGET["native_qa"] - kinds["native"])}
    return out


def vietnamese(docs, qa, fl, ann, rows) -> dict:
    vi = [d for d in docs if d["language"] == "vi"]
    by_source = {s: stage_table([d for d in vi if d["source_dataset"] == s], qa, fl)
                 for s in sorted({d["source_dataset"] for d in vi})}
    primary, overlapping = defaultdict(Counter), defaultdict(Counter)
    for d in vi:
        f = fl[d["canonical_document_id"]]
        first = next((s for s in STAGES if s in f), None)
        primary[d["source_dataset"]][f.get(first, "none")] += 1
        for s, reason in f.items():
            if s not in ("verified", "cleared", "frozen", "candidate"):
                overlapping[d["source_dataset"]][reason] += 1
    # VietFinTab structure: id = vietfintab-..., original_source_id = ISSUER/ISSUER_PERIOD_YEAR_n
    vf = [d for d in vi if d["source_dataset"] == "VietFinTab"]
    hit = {r["canonical_document_id"] for r in rows if r["level"] >= 2 and r["reference_label"] != "P1"}
    ocr = {r["canonical_document_id"] for r in ann("ocr.jsonl") if r.get("regions")}
    issuer = lambda d: d["original_source_id"].split("/")[0]
    units = {"table": lambda d: d["canonical_document_id"], "report": lambda d: d["document_family_id"],
             "issuer": issuer}
    levels = {}
    for name, key in units.items():
        held = {key(d) for d in vf if d["canonical_document_id"] in hit}
        free = [d for d in vf if key(d) not in held]
        levels[name] = {"units": len({key(d) for d in vf}), "units_with_external_L2plus": len(held),
                        "units_free": len({key(d) for d in free}), "images_free": len(free)}
    structure = {"issuers": len({issuer(d) for d in vf}),
                 "reports": len({d["document_family_id"] for d in vf}),
                 "reporting_periods": len({tuple(d["original_source_id"].split("/")[1].split("_")[1:-1]) for d in vf}),
                 "original_documents": len({d["document_family_id"] for d in vf}), "pages": "UNKNOWN (source gives tables only)",
                 "tables": len(vf), "ocr_annotated_tables": sum(d["canonical_document_id"] in ocr for d in vf),
                 "internal_identity_groups": len({d["confirmed_group_id"] for d in vf}),
                 "split_groups": len({d["split_group_id"] for d in vf}),
                 "independence_if_holds_propagated_at": levels}
    return {"labelled": len(vi), "by_source": by_source, "primary_exclusion": primary,
            "overlapping_flags": overlapping, "vietfintab": structure}


def transition(docs, rows, previous: Path, out: Path) -> dict:
    """Item ledger for every image previously held only by similar_layout."""
    old = read_json(sub("isolation") / previous.name / "lineage_overlay.json")
    ev = defaultdict(dict)
    for r in rows:
        ev[r["canonical_document_id"]][r["reference_label"]] = {"level": f"L{r['level']}", "signals": r["signals"]}
    ledger, matrix, full = [], Counter(), Counter()
    by_id = {d["canonical_document_id"]: d for d in docs}
    for cid, o in sorted(old.items()):
        d = by_id.get(cid)
        after = f"{d['evidence_level']}/{d['lineage_status']}/{d['role']}" if d else "not_in_new_build"
        full[(f"{o['lineage_status']}/{o['role']}", after)] += 1
        h = o["hold_reasons"]
        if not h or not all(t.endswith("similar_layout") for t in h):
            continue
        held = d["lineage_status"] != "unresolved"
        own = int(d["evidence_level"][1]) >= 2
        reason = ("own_evidence_L2plus" if own else "group_member_evidence") if held else \
            ("released_to_candidate" if d["role"] == "evaluation_candidate" else "released_but_not_candidate_" + d["role"])
        matrix[(d["evidence_level"], reason)] += 1
        ledger.append({"canonical_document_id": cid, "source": d["source_dataset"], "previous_tags": h,
                       "evidence_level": d["evidence_level"], "per_reference": ev.get(cid, {}),
                       "lineage_status": d["lineage_status"], "role": d["role"], "disposition": reason})
    write_jsonl(out / "weak_similarity_ledger.jsonl", ledger)
    return {"weak_only_records": len(ledger),
            "weak_matrix": {f"{a}|{b}": n for (a, b), n in sorted(matrix.items())},
            "by_source": {s: dict(Counter(x["disposition"] for x in ledger if x["source"] == s))
                          for s in sorted({x["source"] for x in ledger})},
            "all_records_before_after": {f"{a} -> {b}": n for (a, b), n in sorted(full.items())}}


def conservation(docs, qa, ann, cons_path: Path) -> dict:
    """Raw QA rows (independent count) against canonical + quarantined + collapsed, per source."""
    if not cons_path.exists():
        return {"state": "UNAVAILABLE"}
    cons = read_json(cons_path)["sources"]
    src = {d["canonical_document_id"]: d["source_dataset"] for d in docs}
    kept = Counter(src[c] for c, v in qa.items() for _ in v)
    bad = Counter(src[b["row"]["canonical_document_id"]] for b in ann("quarantined.jsonl") if b["task"] == "vqa")
    rep = Counter()
    for c in ann("collapsed.jsonl"):
        rep[src[c["canonical_document_id"]]] += c["dropped_rows"]
    images = Counter(src.values())
    out = {}
    for name, c in cons.items():
        row = {"canonical_images": images[name]}
        if "image" in c:
            row["raw_image_records"] = c["image"]["distinct_image_bytes"] if name == "MMDocBench" else c["image"]["image_rows"]
            row["images_balanced"] = row["raw_image_records"] == images[name]
        if "qa" in c:
            # the unlabelled TAT-DQA test file repeats test_gold without answers and is not loaded
            unused = sum(f["rows"] for f in c["files"] if f["path"].endswith("tatdqa_dataset_test.json"))
            raw = c["original_rows"] - unused
            row.update(raw_qa_rows=raw, unlabelled_copy_not_loaded=unused, canonical_qa=kept[name],
                       quarantined=bad[name], collapsed_identical=rep[name], unaccounted=raw - kept[name] - bad[name] - rep[name])
        out[name] = row
    return out


def compute(build: Path, previous: Path | None, cons_path: Path) -> dict:
    docs, qa, ann, iso = load(build)
    rows = read_jsonl(iso / "evidence.jsonl")
    fl = flags(docs, qa)
    out = sub("reports") / f"accounting_{build.name}"
    out.mkdir(parents=True, exist_ok=True)
    write_jsonl(out / "dispositions.jsonl",
                [{"canonical_document_id": d["canonical_document_id"], "source": d["source_dataset"], "role": d["role"],
                  "lineage_status": d["lineage_status"], "evidence_level": d["evidence_level"],
                  "primary_exclusion": next((s for s in STAGES if s in fl[d["canonical_document_id"]]), None),
                  "flags": fl[d["canonical_document_id"]]} for d in docs])
    cand = [d for d in docs if d["role"] == "evaluation_candidate" and not d.get("duplicate_of")]
    p1 = [d for d in docs if d.get("p1_overlap")]
    return {
        "build": build.name,
        "downloaded_image_records": len(docs),
        "unique_images": sum(not d.get("duplicate_of") for d in docs),
        "stages": stage_table(docs, qa, fl),
        "candidates_by_source_domain_language": {"|".join(k): n for k, n in sorted(Counter(
            (d["source_dataset"], d["domain"], d["language"]) for d in cand).items())},
        "p1_overlap": {"images": len(p1), "by_level_role_source": {"|".join(k): n for k, n in sorted(Counter(
            (d["p1_overlap"]["level"], d["role"], d["source_dataset"]) for d in p1).items())},
            "held_by_P1_prior_rule": sum(any("P1_prior_rule" in t for t in d["hold_reasons"]) for d in p1)},
        "vietnamese": vietnamese(docs, qa, fl, ann, rows),
        "weak_similarity": transition(docs, rows, previous, out) if previous else None,
        "qa_conservation": conservation(docs, qa, ann, cons_path),
    }


def markdown(r: dict) -> str:
    L = [f"# P3.1 accounting — build `{r['build']}`", "", "Counts only.", "",
         f"Image records {r['downloaded_image_records']}; unique images {r['unique_images']}.", "", "## Stages", "",
         "| Stage | Images | VI | EN | Other | Families | Split groups | Native QA | Machine QA | VI+EN deficit | VI deficit | EN deficit | Native QA deficit |",
         "|---|" + "---:|" * 12]
    for s, v in r["stages"].items():
        d = v["deficit"]
        L.append(f"| {s} | {v['images']} | {v['vi_images']} | {v['en_images']} | {v['other_language_images']} | "
                 f"{v['document_families']} | {v['split_groups']} | {v['qa']['native']} | {v['qa']['machine_unverified']} | "
                 f"{d['vi_en_images']} | {d['vi_images']} | {d['en_images']} | {d['native_qa']} |")
    L += ["", "Human-authored and human-verified machine QA: 0 at every stage.", "",
          "The `candidate` stage needs source-native annotation. Images with the candidate role, before that requirement "
          "(duplicates excluded), are listed by source below.", "",
          "## Candidate-role images by source, domain, language", "", "| Source / domain / language | Images |", "|---|---:|"]
    L += [f"| {k.replace('|', ' / ')} | {n} |" for k, n in r["candidates_by_source_domain_language"].items()]
    v = r["vietnamese"]
    L += ["", "## Vietnamese attrition", "", "| Source | " + " | ".join(STAGES) + " |", "|---|" + "---:|" * len(STAGES)]
    L += [f"| {s} | " + " | ".join(str(t[x]["images"]) for x in STAGES) + " |" for s, t in v["by_source"].items()]
    for title, key in (("Primary exclusion (mutually exclusive)", "primary_exclusion"), ("Overlapping flags", "overlapping_flags")):
        L += ["", f"### {title}", "", "| Source | Reason | Images |", "|---|---|---:|"]
        L += [f"| {s} | {k} | {n} |" for s, c in v[key].items() for k, n in sorted(c.items())]
    vf = v["vietfintab"]
    L += ["", "### VietFinTab structure", ""] + [f"- {k}: {x}" for k, x in vf.items() if k != "independence_if_holds_propagated_at"]
    L += ["", "Effect of hold granularity (information only; policy unchanged):", "",
          "| Unit | Units | With external L2+ | Free units | Free images |", "|---|---:|---:|---:|---:|"]
    L += [f"| {k} | {x['units']} | {x['units_with_external_L2plus']} | {x['units_free']} | {x['images_free']} |"
          for k, x in vf["independence_if_holds_propagated_at"].items()]
    p = r["p1_overlap"]
    L += ["", "## P1 overlap", "", f"{p['images']} images show some signal against the P1 pool; only the L4 rows are identical copies (L1 and L2 are look-alikes). "
          f"{p['held_by_P1_prior_rule']} of them sit in a group held by P1's prior rule.",
          "", "| Level / role / source | Images |", "|---|---:|"]
    L += [f"| {k.replace('|', ' / ')} | {n} |" for k, n in p["by_level_role_source"].items()]
    w = r["weak_similarity"]
    if w:
        L += ["", "## Weak-similarity-only records", "", f"{w['weak_only_records']} records re-evaluated.", "",
              "| New level / disposition | Images |", "|---|---:|"]
        L += [f"| {k.replace('|', ' / ')} | {n} |" for k, n in w["weak_matrix"].items()]
        L += ["", "### All records, before to after", "", "| Transition | Images |", "|---|---:|"]
        L += [f"| {k} | {n} |" for k, n in w["all_records_before_after"].items()]
    L += ["", "## QA conservation", "", "| Source | Raw QA | Canonical | Quarantined | Collapsed | Unaccounted |", "|---|---:|---:|---:|---:|---:|"]
    L += [f"| {s} | {c['raw_qa_rows']} | {c['canonical_qa']} | {c['quarantined']} | {c['collapsed_identical']} | {c['unaccounted']} |"
          for s, c in r["qa_conservation"].items() if isinstance(c, dict) and "raw_qa_rows" in c]
    L += ["", "| Source | Raw image records | Canonical | Balanced |", "|---|---:|---:|---|"]
    L += [f"| {s} | {c['raw_image_records']} | {c['canonical_images']} | {c['images_balanced']} |"
          for s, c in r["qa_conservation"].items() if isinstance(c, dict) and "raw_image_records" in c]
    return "\n".join(L) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("build", type=Path)
    ap.add_argument("--previous", type=Path)
    a = ap.parse_args(argv)
    cons = sub("reports") / "conservation.json"
    r = compute(a.build, a.previous, cons)
    write_json(sub("reports") / f"accounting_{a.build.name}.json", r)
    atomic_write_text(sub("reports") / f"accounting_{a.build.name}.md", markdown(r))
    print(markdown(r))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
