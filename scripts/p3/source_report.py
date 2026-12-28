"""Build data/p3/source_registry.json (public metadata only) and docs/p3/source_selection_report.md."""
from __future__ import annotations

import glob
import json
from collections import Counter
from pathlib import Path

from . import registry
from .common import p3_root, read_json, write_json


def main():
    facts = registry.load_facts([Path(p) for p in sorted(glob.glob(str(p3_root() / "inventory/discovery/*.json")))])
    dec = read_json(Path("data/p3/source_decisions.json"))
    rows = registry.sanitize(registry.merge(facts, dec))
    slim = []
    for r in rows:  # drop bulky evidence arrays from the committed registry; keep URLs + license + status
        r = dict(r)
        r["evidence_count"] = len(r["evidence"]) if isinstance(r.get("evidence"), list) else 0
        r.pop("evidence", None)
        slim.append(r)
    write_json(Path("data/p3/source_registry.json"), slim)
    c = Counter(r["status"] for r in rows)
    L = ["# P3 source discovery and selection", "",
         "Facts were collected by Agent C (read-only HF/GitHub API, cards, papers); every status is a lead (Agent B) decision. `UNKNOWN` means not verifiable in this run. Full registry: [data/p3/source_registry.json](../../data/p3/source_registry.json).", "",
         "## Status summary", "", "| Status | Candidates |", "|---|---:|"]
    for k in registry.STATUSES + ("UNDECIDED",):
        L.append(f"| {k} | {c.get(k, 0)} |")
    L += ["", "## Source comparison matrix", "",
          "| Candidate | Status | Lang (stated) | Licence (as stated) | Images | QA | Size | Access | Acquired in P3 |", "|---|---|---|---|---:|---:|---:|---|---|"]
    order = {s: i for i, s in enumerate(registry.STATUSES)}
    def fmt(v, n=34):
        s = json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else str(v)
        return s.replace("|", "/")[:n]
    for r in sorted(rows, key=lambda r: (order.get(r["status"], 99), r["candidate_id"])):
        sz = r["size_bytes_total"]
        sz = f"{sz/1e9:.1f} GB" if isinstance(sz, (int, float)) else "UNKNOWN"
        L.append(f"| {r['candidate_id']} | {r['status']} | {fmt(r['languages_stated'], 22)} | {fmt(r['license'], 30)} | {fmt(r['num_images'], 10)} | {fmt(r['num_questions'], 10)} | {sz} | {fmt(r['download_feasibility'], 16)} | {'yes' if r['inclusion'].get('acquire') else 'no'} |")
    L += ["", "## Rationale per candidate", ""]
    for r in sorted(rows, key=lambda r: (order.get(r["status"], 99), r["candidate_id"])):
        L.append(f"- **{r['candidate_id']}** `{r['status']}` — {r['status_rationale']}" + (f" (overlap risk: {r['stlight_bind_overlap_risk']})" if r['stlight_bind_overlap_risk'] != "UNKNOWN" else ""))
    Path("docs/p3").mkdir(parents=True, exist_ok=True)
    Path("docs/p3/source_selection_report.md").write_text("\n".join(L) + "\n", encoding="utf8")
    print(dict(c), len(rows))


if __name__ == "__main__":
    main()
