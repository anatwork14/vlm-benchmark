"""Source registry: merges Agent C fact files with Agent B (lead) decisions.

Agent C files carry facts only. Status/recommendation come exclusively from
``data/p3/source_decisions.json`` (lead-authored). A candidate without a lead
decision is reported as UNDECIDED, never auto-accepted.
"""
from __future__ import annotations

import json
from pathlib import Path

from .common import read_json, write_json

STATUSES = ("ACCEPT_CANDIDATE", "DEVELOPMENT_ONLY", "QUARANTINE", "REJECT",
            "BLOCKED_LICENSE", "BLOCKED_ACCESS", "BLOCKED_LINEAGE")
FACT_KEYS = ("candidate_id", "name", "official_source_urls", "paper_url_or_doi", "hf_repo_ids", "github_repos",
             "upstream_dataset", "revision", "size_bytes_total", "unique_documents", "num_images", "num_questions",
             "languages_stated", "language_distribution", "domain_distribution", "supported_tasks",
             "annotation_granularity", "bbox_available", "coordinate_convention", "official_splits", "license",
             "license_url", "license_conflicts", "research_use_restrictions", "redistribution_restrictions",
             "external_api_restrictions", "pii_risk", "known_upstream_overlaps", "download_feasibility",
             "access_requirement", "file_formats", "evidence", "observations")


def load_facts(paths: list[Path]) -> dict[str, dict]:
    out = {}
    for p in paths:
        for r in read_json(p):
            cid = r["candidate_id"]
            if cid in out:
                raise ValueError("duplicate candidate_id " + cid)
            for k in FACT_KEYS:
                r.setdefault(k, "UNKNOWN")  # absent => UNKNOWN, never invented
            out[cid] = r
    return out


def merge(facts: dict[str, dict], decisions: dict[str, dict]) -> list[dict]:
    rows, aliases = [], {}
    for cid, d in decisions.items():
        if d.get("duplicate_of"):
            aliases.setdefault(d["duplicate_of"], []).append(cid)
    for cid, f in sorted(facts.items()):
        d = decisions.get(cid)
        if d and d.get("duplicate_of"):
            continue
        status = d["status"] if d else "UNDECIDED"
        if d and status not in STATUSES:
            raise ValueError(f"{cid}: bad status {status}")
        rows.append({**f, "status": status,
                     "status_rationale": d["rationale"] if d else "no lead decision recorded",
                     "stlight_bind_overlap_risk": (d or {}).get("starlight_bind_overlap_risk", "UNKNOWN"),
                     "inclusion": (d or {}).get("inclusion", {}), "decided_by": "Agent B" if d else None,
                     "alias_candidate_ids": sorted(aliases.get(cid, []))})
    orphan = set(decisions) - set(facts)
    if orphan:
        raise ValueError(f"decisions without facts: {sorted(orphan)}")
    return rows


def sanitize(rows: list[dict]) -> list[dict]:
    """Registry is public metadata only (URLs, hashes, license text); strip local paths."""
    s = json.dumps(rows, ensure_ascii=False)
    if "/home/" in s or "private/p3" in s:
        raise ValueError("local path leaked into registry")
    return rows
