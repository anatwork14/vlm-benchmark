"""Quarantine transition matrix, L2 adjudication summary, coverage report and the private human queue.

    python -m scripts.p3.quarantine_report <build_dir> --previous-isolation DIR --doc docs/p3/quarantine_p32.md

The committed document holds counts only.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from pathlib import Path

from .common import read_json, read_jsonl, sub, write_jsonl
from .run_isolation import P1_HOLD_DHASH, P1_HOLD_REFS


def table(head: list[str], rows: list[list]) -> str:
    fmt = lambda r: "| " + " | ".join(f"{x:,}" if isinstance(x, int) else str(x) for x in r) + " |"
    return "\n".join([fmt(head), "|" + "---|" * len(head), *map(fmt, rows)]) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("build", type=Path)
    ap.add_argument("--previous-isolation", type=Path, required=True)
    ap.add_argument("--doc", type=Path, required=True)
    a = ap.parse_args(argv)
    iso = sub("isolation") / a.build.name
    docs = {d["canonical_document_id"]: d for d in read_jsonl(a.build / "documents.jsonl")}
    new, old = read_json(iso / "lineage_overlay.json"), read_json(a.previous_isolation / "lineage_overlay.json")
    ledger = read_jsonl(iso / "adjudication_ledger.jsonl")
    rep, matrix = read_json(iso / "isolation_report.json"), read_json(iso / "overlap_matrix.json")["matrix"]

    state = lambda o: f"{o['role']} / {o['evidence_level']}"
    moves = Counter((state(old[c]), state(new[c])) for c in new)
    roles = Counter((old[c]["role"], new[c]["role"]) for c in new)
    out = [f"# Quarantine propagation, adjudication and isolation coverage\n\nBuild `{a.build.name}`. Counts only. "
           "Nothing here grants evaluation clearance.\n\n## Role transitions (P3.1 to P3.2)\n",
           table(["before", "after", "images"], [[*k, v] for k, v in sorted(roles.items())]),
           "\n## Role and evidence-level transitions\n",
           table(["before", "after", "images"], [[*k, v] for k, v in sorted(moves.items())])]

    # P1's rule: a P1-identical image with dHash <= 6 against STARLIGHT or BIND
    prev_ev = read_jsonl(a.previous_isolation / "evidence.jsonl")
    p1 = {r["canonical_document_id"] for r in prev_ev if r["reference_label"] == "P1" and r["level"] == 4}
    flagged = sorted({r["canonical_document_id"] for r in prev_ev if r["reference_label"] in P1_HOLD_REFS
                      and r["min_dhash"] <= P1_HOLD_DHASH and r["canonical_document_id"] in p1})
    groups = {old[c]["split_group_id"] for c in flagged}
    members = [c for c, o in old.items() if o["split_group_id"] in groups and o["role"] == "quarantine"]
    out += ["\n## Records held by P1's earlier rule\n",
            f"The rule flags {len(flagged)} P1 copies directly. P3.1 held {len(members):,} images in their conservative groups. "
            "Their P3.2 roles (other evidence, such as a listed identifier, also applies):\n\n",
            table(["P3.2 role", "images"], [[k, v] for k, v in sorted(Counter(new[c]["role"] for c in members).items())]),
            "\nThe directly flagged copies:\n\n",
            table(["P3.2 evidence level", "role", "images"],
                  [[*k, v] for k, v in sorted(Counter((new[c]["evidence_level"], new[c]["role"]) for c in flagged).items())])]

    old_l2 = [c for c, o in old.items() if o["evidence_level"] == "L2"]
    own = {r["canonical_document_id"] for r in read_jsonl(a.previous_isolation / "evidence.jsonl")
           if r["level"] == 2 and r["reference_label"] != "P1"}
    res = Counter((docs[c]["source_dataset"], new[c]["evidence_level"], new[c]["role"]) for c in old_l2)
    out += [f"\n## The {len(old_l2)} P3.1 L2 records\n",
            f"{len(set(old_l2) & own)} had their own image evidence against STARLIGHT or BIND; these were the console's external "
            f"suspects. The other {len(set(old_l2) - own)} were L2 only through P1's earlier rule, so they had no suspect "
            "image attached and did not appear in that queue. Both kinds are in the queue now.\n\n",
            table(["source", "P3.2 level", "role", "images"], [[*k, v] for k, v in sorted(res.items())])]
    out += ["\n## Adjudication ledger (per image and reference)\n",
            table(["origin", "automatic verdict", "basis", "final", "entries"],
                  [[*k, v] for k, v in sorted(Counter((e["origin"], e["automatic"]["verdict"], e["automatic"]["basis"],
                                                       e["final_level"]) for e in ledger).items())])]

    unresolved = defaultdict(list)
    for e in ledger:
        if e["final_level"] == "L2":
            unresolved[e["canonical_document_id"]].append(e)
    rank = lambda c: (docs[c]["language"] != "vi", new[c]["role"] == "development", docs[c]["source_dataset"], c)
    queue = [{"canonical_document_id": c, "source": docs[c]["source_dataset"], "priority": i + 1,
              "references": [{"label": e["reference_label"], "origin": e["origin"], "n_suspects": e.get("n_suspects", 0),
                              "suspects": e.get("suspects", [])[:6]} for e in unresolved[c]]}
             for i, c in enumerate(sorted(unresolved, key=rank))]
    write_jsonl(sub("review") / f"l2_queue_{a.build.name}.jsonl", queue)
    out += [f"\n## Unresolved human decisions: {len(queue)} images\n",
            "Private queue `private/p3/review/l2_queue_<build>.jsonl`, Vietnamese and non-development records first. "
            "Verdicts go through the console export into `external_adjudications.jsonl`.\n\n",
            table(["source", "images"], [[k, v] for k, v in sorted(Counter(q["source"] for q in queue).items())])]

    cov = []
    for m in matrix:
        man = m.get("inventory_manifest")
        opaque = m.get("opaque_entries", 0)
        completeness = ("own prior pool" if m["label"] == "P1" else
                        "none" if m["state"] in ("MISSING", "EMPTY") else
                        "owner declares complete" if man and man.get("owner_declares_complete") else
                        "unknown: authorized directories only")
        detect = ("none" if m["state"] in ("MISSING", "EMPTY") else
                  "exact and perceptual only" if opaque and not m.get("reference_images") else
                  "exact, identifier, perceptual, pixel-checked")
        cov.append([m["label"], m["state"], m.get("reference_images", 0), opaque, completeness, detect,
                    (m.get("reference_tree_sha256") or "")[:12] if m.get("reference_images") else "-",
                    m.get("identifiers_listed", 0)])
    out += ["\n## External isolation coverage\n",
            table(["reference", "state", "images", "opaque rows", "inventory completeness", "detection", "revision (content hash)",
                   "identifiers listed"], cov),
            "\nIncluded directories:\n\n",
            "".join(f"- {m['label']}: {', '.join('`' + d + '`' for d in m.get('included_dirs', [])) or 'none'}\n" for m in matrix),
            "\nExcluded and never opened: `trustworthy-vlm/runs/starlight-tritask-confirm`, `data/bind_v14_pilot_eval_sealed`, "
            "`data/BIND-Natural-v1/raw_private`, and any path named sealed, confirm, holdout or raw_private.\n\n"
            "Residual uncertainty: the sealed and missing populations, edits that defeat image matching, references that name a "
            "record in a form not recognised (only CORD, SROIE and ChartQA identifiers are), and model pretraining data.\n"]
    out += [f"\nIsolation state: **{rep['state']}**.\n"]
    a.doc.write_text("".join(out), encoding="utf8")
    print("queue", len(queue), "->", a.doc)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
