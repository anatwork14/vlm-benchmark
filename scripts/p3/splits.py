"""Deterministic, group-aware role assignment and pool selection.

* Selection depends ONLY on metadata + SHA-256 order. Model predictions are never read.
* A split group takes the most restrictive role of any member (so groups never straddle roles).
* Official train splits are never silently repurposed: they become ``development``.
* ``frozen_evaluation`` is never assigned here; it requires an explicit freeze step
  after lineage and review decisions are resolved.
"""
from __future__ import annotations

from collections import defaultdict

from .common import sha256_bytes

DEV_ONLY_SOURCES = {"DocVQA", "InfographicVQA", "MP-DocVQA", "SP-DocVQA", "DocVQA-family"}
RESTRICTIVENESS = {"quarantine": 4, "development": 3, "engineering_fixture": 2,
                   "evaluation_candidate": 1, "frozen_evaluation": 0}


def doc_role(d: dict, dev_only_sources=DEV_ONLY_SOURCES, source_policy: dict | None = None) -> str:
    sp = (source_policy or {}).get(d["source_dataset"], {})
    if d["license_status"] == "blocked" or d["lineage_status"] in ("quarantined", "cross_project_hold"):
        return "quarantine"  # checked first: lineage/licence holds beat every other role
    if d.get("origin") == "synthetic":
        return "engineering_fixture"
    if d["source_dataset"] in dev_only_sources or d.get("upstream_family") in dev_only_sources or sp.get("development_only"):
        return "development"
    if d["original_split"] == "train":
        return "development"
    return "evaluation_candidate"


def assign_roles(docs: list[dict], groups: dict[str, str], source_policy: dict | None = None) -> dict[str, str]:
    base = {d["canonical_document_id"]: doc_role(d, source_policy=source_policy) for d in docs}
    splits_of = defaultdict(set)
    for d in docs:
        splits_of[d["document_family_id"]].add(d.get("original_split"))
    for d in docs:
        cid = d["canonical_document_id"]
        if len(splits_of[d["document_family_id"]]) > 1 and RESTRICTIVENESS[base[cid]] < RESTRICTIVENESS["development"]:
            base[cid] = "development"
    worst = {}
    for cid, g in groups.items():
        if g not in worst or RESTRICTIVENESS[base[cid]] > RESTRICTIVENESS[worst[g]]:
            worst[g] = base[cid]
    return {cid: worst[groups[cid]] for cid in base}


def _order(key: str, seed: str) -> str:
    return sha256_bytes((seed + "|" + key).encode())


def select_pool(docs: list[dict], roles: dict[str, str], groups: dict[str, str], quotas: dict,
                *, reserve_factor: float = 1.25, seed: str = "p3-selection-1") -> dict:
    """quotas: {(language, domain): n_images}. Only ``evaluation_candidate`` docs are eligible.
    Round-robin over diversity keys (issuer/merchant/template) with hash ordering,
    taking at most one image per split group per pass to avoid single-group dominance.
    Returns {"selected": [...], "reserve": [...], "shortfall": {cell: n}}."""
    cells = defaultdict(list)
    for d in docs:
        if roles[d["canonical_document_id"]] == "evaluation_candidate":
            cells[(d["language"], d["domain"])].append(d)
    selected, reserve, shortfall = [], [], {}
    for cell, need in sorted(quotas.items()):
        pool = cells.get(cell, [])
        bykey = defaultdict(list)
        for d in pool:
            bykey[d.get("diversity_key") or groups[d["canonical_document_id"]]].append(d)
        for k in bykey:
            bykey[k].sort(key=lambda d: _order(d["canonical_document_id"], seed))
        ordered, used_groups = [], defaultdict(int)
        keys = sorted(bykey, key=lambda k: _order(k, seed))
        passes = 0
        while any(bykey.values()) and passes < 10000:
            for k in keys:
                if not bykey[k]:
                    continue
                d = bykey[k].pop(0)
                g = groups[d["canonical_document_id"]]
                # at most one image per conservative group in the first pass(es)
                if used_groups[g] > passes:
                    bykey[k].append(d)  # defer
                    continue
                used_groups[g] += 1
                ordered.append(d["canonical_document_id"])
            passes += 1
        target_res = int(need * reserve_factor)
        selected += ordered[:need]
        reserve += ordered[need:target_res]
        if len(ordered) < need:
            shortfall[f"{cell[0]}|{cell[1]}"] = need - len(ordered)
    return {"selected": selected, "reserve": reserve, "shortfall": shortfall}


def group_independence(docs: list[dict], groups: dict[str, str], ids: list[str]) -> dict:
    byid = {d["canonical_document_id"]: d for d in docs}
    g = {groups[i] for i in ids}
    fams = {byid[i]["document_family_id"] for i in ids}
    return {"images": len(ids), "independent_groups": len(g), "document_families": len(fams)}
