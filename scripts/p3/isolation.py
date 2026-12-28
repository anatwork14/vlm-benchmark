"""P3 multi-signal isolation engine.

Signals (never a single dHash threshold):
  S1 file_sha256        S2 pixel_sha256      S3 source/upstream id lineage
  S4 pdf/page identity  S5 aHash+dHash+pHash (>=2 of 3 within threshold)
  S6 crop windows       S7 OCR transcript MinHash/Jaccard  S8 QA hash
  S9 document-family / template relations

Relationship classes: exact_duplicate, derived_duplicate, same_source_document,
same_page_different_questions, same_template_different_content, similar_layout,
false_positive, unresolved_relationship.

A missing reference inventory is reported as UNKNOWN; this module never
returns PASS for cross-project independence unless every required reference
has full coverage (it currently cannot, because sealed sets are opaque).
Reference images are fingerprinted locally; only hashes are cached.
"""
from __future__ import annotations

import io
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from PIL import Image

from .common import (canonical_json, hamming_hex, image_fingerprint, read_json,
                     read_jsonl, sha256_bytes, write_json, write_jsonl)

IMG_EXT = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp"}
DHASH_T, AHASH_T, PHASH_T = 6, 6, 8
SEALED_PATTERNS = ("sealed", "raw_private", "confirm", "holdout", "heldout")
RELATIONS = ("exact_duplicate", "derived_duplicate", "same_source_document",
             "same_page_different_questions", "same_template_different_content",
             "similar_layout", "false_positive", "unresolved_relationship")
CONFIRMED = {"exact_duplicate", "derived_duplicate", "same_source_document",
             "same_page_different_questions"}


def is_sealed_path(p: Path) -> bool:
    low = [s.lower() for s in Path(p).parts]
    return any(pat in part for part in low for pat in SEALED_PATTERNS)


# ---- fingerprints ----------------------------------------------------------

def _u64(hexes):
    return np.array([int(h, 16) for h in hexes], dtype=np.uint64)


def window_dhashes(raw: bytes) -> list[str]:
    """dHash of nine overlapping half-size windows (3x3 grid) for crop detection."""
    with Image.open(io.BytesIO(raw)) as im:
        im.load()
        g = im.convert("L")
    w, h = g.size
    out = []
    for iy in range(3):
        for ix in range(3):
            x0, y0 = int(ix * w * 0.25), int(iy * h * 0.25)
            c = g.crop((x0, y0, x0 + w // 2, y0 + h // 2)).resize((9, 8), Image.Resampling.BILINEAR)
            a = np.asarray(c, dtype=np.float32)
            bits = (a[:, 1:] > a[:, :-1]).flatten()
            v = 0
            for b in bits:
                v = (v << 1) | int(bool(b))
            out.append(f"{v:016x}")
    return out


def fingerprint_file(path: Path) -> dict:
    raw = Path(path).read_bytes()
    fp = image_fingerprint(raw)
    fp["windows"] = window_dhashes(raw)
    return fp


def build_reference_index(label: str, dirs: list[Path], cache_path: Path | None = None) -> dict:
    """Fingerprint every readable image under ``dirs`` (symlinks and sealed-named
    paths skipped). Incremental: unchanged (path,size,mtime) entries are reused.
    Returns {label, state, entries, per_dir stats}."""
    cache = {}
    if cache_path and Path(cache_path).exists():
        for r in read_jsonl(cache_path):
            cache[r["key"]] = r
    entries, per_dir, skipped_sealed = [], {}, []
    for d in map(Path, dirs):
        stat = Counter()
        if not d.is_dir():
            per_dir[str(d)] = {"state": "MISSING"}
            continue
        if is_sealed_path(d):
            skipped_sealed.append(str(d))
            per_dir[str(d)] = {"state": "SKIPPED_SEALED"}
            continue
        for p in sorted(d.rglob("*")):
            if p.is_symlink() or p.suffix.lower() not in IMG_EXT or not p.is_file():
                continue
            if is_sealed_path(p.relative_to(d)):
                stat["skipped_sealed"] += 1
                continue
            st = p.stat()
            key = f"{p}|{st.st_size}|{st.st_mtime_ns}"
            rec = cache.get(key)
            if rec is None:
                try:
                    fp = fingerprint_file(p)
                except Exception:
                    stat["unreadable"] += 1
                    continue
                rec = {"key": key, "dir": str(d), "name": p.name, **fp}
            entries.append(rec)
            stat["decoded"] += 1
        per_dir[str(d)] = {"state": "SCANNED", **stat}
    if cache_path:
        write_jsonl(cache_path, entries)
    decoded = sum(v.get("decoded", 0) for v in per_dir.values())
    return {"label": label, "state": "PARTIAL" if decoded else "EMPTY", "entries": entries,
            "per_dir": per_dir, "skipped_sealed": skipped_sealed}


def load_opaque_exclusions(path: Path) -> dict:
    """Owner-provided opaque exclusion IDs: JSONL {kind,value}. kinds:
    file_sha256, pixel_sha256, source_id, upstream_id, question_hash, text_minhash."""
    out = defaultdict(set)
    for r in read_jsonl(path):
        if r.get("kind") not in {"file_sha256", "pixel_sha256", "source_id", "upstream_id",
                                 "question_hash", "text_minhash"}:
            raise ValueError("bad opaque exclusion kind")
        out[r["kind"]].add(str(r["value"]))
    return out


# ---- text signals ----------------------------------------------------------

def norm_text(t: str) -> str:
    return " ".join(unicodedata.normalize("NFC", t).casefold().split())


def shingles(text: str, k: int = 5) -> set[int]:
    t = re.sub(r"\s+", " ", norm_text(text))
    if len(t) < k:
        return {hash(t) & 0xFFFFFFFF} if t else set()
    return {int(sha256_bytes(t[i:i + k].encode())[:8], 16) for i in range(len(t) - k + 1)}


def minhash(sh: set[int], n: int = 64) -> list[int]:
    if not sh:
        return []
    arr = np.fromiter(sh, dtype=np.uint64)
    out = []
    for i in range(n):
        a = np.uint64(0x9E3779B97F4A7C15 * (2 * i + 1) & 0xFFFFFFFFFFFFFFFF)
        out.append(int(((arr * a) >> np.uint64(32)).min()))
    return out


def jaccard_est(a: list[int], b: list[int]) -> float | None:
    if not a or not b:
        return None
    return sum(x == y for x, y in zip(a, b)) / len(a)


def qa_hash(question: str, answers: list[str], context: str = "") -> str:
    return sha256_bytes(canonical_json([norm_text(context), norm_text(question),
                                        sorted(norm_text(a) for a in answers)]).encode())


# ---- pairwise classification ----------------------------------------------

def hash_signal(a: dict, b: dict) -> dict:
    """Hash-distance evidence between two perceptual-hash dicts."""
    d = hamming_hex(a["dhash"], b["dhash"])
    ah = hamming_hex(a["ahash"], b["ahash"])
    p = hamming_hex(a["phash"], b["phash"]) if "phash" in a and "phash" in b else None
    hits = int(d <= DHASH_T) + int(ah <= AHASH_T) + int(p is not None and p <= PHASH_T)
    return {"dhash": d, "ahash": ah, "phash": p, "hits": hits}


def classify_pair(a: dict, b: dict, *, text_sim: float | None = None,
                  adjudicated: dict | None = None) -> dict:
    """Deterministic relation label for candidate records a, b (canonical docs with
    hashes, ids). ``adjudicated`` maps frozenset ids -> human relation and wins."""
    key = "|".join(sorted((a["canonical_document_id"], b["canonical_document_id"])))
    if adjudicated and key in adjudicated:
        return {"relation": adjudicated[key], "basis": "human_adjudication", "pair": key}
    sig = []
    if a["file_sha256"] == b["file_sha256"]:
        sig.append("file_sha256")
    if a["pixel_sha256"] == b["pixel_sha256"]:
        sig.append("pixel_sha256")
    same_src = (a["source_dataset"], a["original_source_id"]) == (b["source_dataset"], b["original_source_id"])
    same_up = a["upstream_source_id"] == b["upstream_source_id"] and a["upstream_source_id"] != "UNKNOWN"
    same_fam = a["document_family_id"] == b["document_family_id"]
    hs = hash_signal(a["perceptual_hashes"], b["perceptual_hashes"])
    base = {"pair": key, "signals": sig, "hash": hs, "text_sim": text_sim}
    if "file_sha256" in sig or "pixel_sha256" in sig:
        rel = "same_page_different_questions" if (a.get("question_id") and b.get("question_id")
                                                   and a["question_id"] != b["question_id"]) else "exact_duplicate"
        return {**base, "relation": rel, "basis": "identity_hash"}
    if same_src or same_up or same_fam:
        return {**base, "relation": "same_source_document", "basis": "lineage_id"}
    if hs["hits"] >= 2:
        if text_sim is not None and text_sim >= 0.9:
            return {**base, "relation": "derived_duplicate", "basis": "hash+text"}
        if text_sim is not None and text_sim < 0.5:
            return {**base, "relation": "same_template_different_content", "basis": "hash+text_diff"}
        return {**base, "relation": "unresolved_relationship", "basis": "hash_only_needs_review"}
    if hs["hits"] == 1:
        if text_sim is not None and text_sim < 0.3:
            return {**base, "relation": "false_positive", "basis": "single_hash+text_diff"}
        return {**base, "relation": "similar_layout", "basis": "single_hash"}
    return {**base, "relation": "false_positive", "basis": "no_signal"}


THUMB_N, BLOCK_T = 128, 28  # second-signal pixel check, see docs/p3/isolation_design.md


def pixel_verifier(docs: list[dict], root: Path):
    """verify(i, js) -> bool mask: is the worst 8x8-block mean absolute grey difference
    of the 128x128 thumbnails below BLOCK_T? Complements the perceptual hashes."""
    T = np.empty((len(docs), THUMB_N, THUMB_N), dtype=np.uint8)
    for i, d in enumerate(docs):
        with Image.open(Path(root) / d["image_path"]) as im:
            T[i] = np.asarray(im.convert("L").resize((THUMB_N, THUMB_N), Image.Resampling.BOX))
    k = THUMB_N // 8

    def verify(i, js):
        diff = np.abs(T[js].astype(np.int16) - T[i]).reshape(-1, k, 8, k, 8).mean(axis=(2, 4))
        return diff.reshape(len(js), -1).max(axis=1) < BLOCK_T

    return verify


def internal_pairs(docs: list[dict], texts: dict[str, list[int]] | None = None,
                   adjudicated: dict | None = None, *, verify=None, stats: Counter | None = None) -> list[dict]:
    """Candidate pairs (vectorized). docs need perceptual_hashes.

    Identity/lineage groups are emitted as chains (same connected components, linear
    size). With ``verify`` a perceptual pair is materialized only if >=2 hashes AND the
    pixel check agree; the other hash matches are only counted in ``stats``."""
    n = len(docs)
    if n < 2:
        return []
    D = _u64([d["perceptual_hashes"]["dhash"] for d in docs])
    A = _u64([d["perceptual_hashes"]["ahash"] for d in docs])
    P = _u64([d["perceptual_hashes"].get("phash", "0" * 16) for d in docs])
    has_p = all("phash" in d["perceptual_hashes"] for d in docs)
    byid = defaultdict(list)
    for i, d in enumerate(docs):
        byid[("f", d["file_sha256"])].append(i)
        byid[("p", d["pixel_sha256"])].append(i)
        byid[("s", d["source_dataset"], d["original_source_id"])].append(i)
        byid[("fam", d["document_family_id"])].append(i)
        if d["upstream_source_id"] != "UNKNOWN":
            byid[("u", d["upstream_source_id"])].append(i)
    cand = set()
    for idx in byid.values():
        cand.update(zip(idx, idx[1:]))
    for i in range(n - 1):
        dd = np.bitwise_count(D[i + 1:] ^ D[i])
        aa = np.bitwise_count(A[i + 1:] ^ A[i])
        pp = np.bitwise_count(P[i + 1:] ^ P[i]) if has_p else np.full(n - i - 1, 99)
        hit = (dd <= DHASH_T).astype(int) + (aa <= AHASH_T) + (pp <= PHASH_T)
        if verify is None:
            js = np.nonzero(hit >= 1)[0] + i + 1
        else:
            js = np.nonzero(hit >= 2)[0] + i + 1
            n_two = len(js)
            if n_two:
                js = js[verify(i, js)]
            if stats is not None:
                stats["single_hash_only"] += int((hit == 1).sum())
                stats["multi_hash_failed_pixel_check"] += n_two - len(js)
        cand.update((i, int(j)) for j in js)
    out = []
    for i, j in sorted(cand):
        a, b = docs[i], docs[j]
        ts = None
        if texts:
            ts = jaccard_est(texts.get(a["canonical_document_id"], []), texts.get(b["canonical_document_id"], []))
        out.append(classify_pair(a, b, text_sim=ts, adjudicated=adjudicated))
    return out


# ---- reference comparison --------------------------------------------------

def compare_to_reference(docs: list[dict], ref: dict, opaque: dict | None = None) -> dict:
    """Compare candidates to one reference inventory. Returns hits + coverage."""
    opaque = opaque or {}
    entries = ref.get("entries", [])
    cov = {"label": ref["label"], "state": ref["state"], "reference_images": len(entries),
           "candidates_checked": len(docs) if (entries or opaque) else 0,
           "candidates_total": len(docs), "per_dir": ref.get("per_dir", {}),
           "skipped_sealed": ref.get("skipped_sealed", []), "opaque_kinds": sorted(opaque)}
    hits = []
    if entries:
        fsha = defaultdict(list)
        psha = defaultdict(list)
        for e in entries:
            fsha[e["file_sha256"]].append(e)
            psha[e["pixel_sha256"]].append(e)
        RD = _u64([e["dhash"] for e in entries])
        RA = _u64([e["ahash"] for e in entries])
        RP = _u64([e["phash"] for e in entries])
        RW = _u64([w for e in entries for w in e["windows"]])
        RW_owner = np.repeat(np.arange(len(entries)), 9)
        for d in docs:
            ph = d["perceptual_hashes"]
            cid = d["canonical_document_id"]
            if d["file_sha256"] in fsha:
                hits.append({"candidate": cid, "relation": "exact_duplicate", "signal": "file_sha256",
                             "reference": fsha[d["file_sha256"]][0]["name"]})
                continue
            if d["pixel_sha256"] in psha:
                hits.append({"candidate": cid, "relation": "exact_duplicate", "signal": "pixel_sha256",
                             "reference": psha[d["pixel_sha256"]][0]["name"]})
                continue
            dd = np.bitwise_count(RD ^ np.uint64(int(ph["dhash"], 16)))
            aa = np.bitwise_count(RA ^ np.uint64(int(ph["ahash"], 16)))
            pp = np.bitwise_count(RP ^ np.uint64(int(ph.get("phash", "0"), 16))) if "phash" in ph else np.full(len(entries), 99)
            nh = (dd <= DHASH_T).astype(int) + (aa <= AHASH_T) + (pp <= PHASH_T)
            m = np.nonzero(nh >= 2)[0]
            if len(m):
                j = int(m[np.argmin(dd[m])])
                hits.append({"candidate": cid, "relation": "unresolved_relationship",
                             "signal": "perceptual>=2of3", "reference": entries[j]["name"],
                             "hash": {"dhash": int(dd[j]), "ahash": int(aa[j]), "phash": int(pp[j])}})
                continue
            m1 = np.nonzero(nh == 1)[0]
            wd = np.bitwise_count(RW ^ np.uint64(int(ph["dhash"], 16)))
            wm = np.nonzero(wd <= 4)[0]
            if len(wm):
                hits.append({"candidate": cid, "relation": "similar_layout", "signal": "crop_window",
                             "reference": entries[int(RW_owner[wm[0]])]["name"]})
            elif len(m1):
                hits.append({"candidate": cid, "relation": "similar_layout", "signal": "single_hash",
                             "reference": entries[int(m1[0])]["name"]})
    if opaque:
        for d in docs:
            cid = d["canonical_document_id"]
            for kind, field in (("file_sha256", "file_sha256"), ("pixel_sha256", "pixel_sha256"),
                                ("source_id", "original_source_id"), ("upstream_id", "upstream_source_id")):
                if kind in opaque and d.get(field) in opaque[kind]:
                    hits.append({"candidate": cid, "relation": "exact_duplicate" if "sha" in kind else "same_source_document",
                                 "signal": "opaque_" + kind, "reference": "opaque"})
    cov["confirmed"] = sum(h["relation"] in CONFIRMED for h in hits)
    cov["suspected_or_unresolved"] = sum(h["relation"] not in CONFIRMED for h in hits)
    return {"coverage": cov, "hits": hits}


# ---- groups & propagation ---------------------------------------------------

class UnionFind:
    def __init__(self):
        self.p = {}

    def find(self, x):
        self.p.setdefault(x, x)
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[max(ra, rb)] = min(ra, rb)


def build_groups(docs: list[dict], pairs: list[dict]) -> dict:
    """confirmed groups (families + confirmed relations) and conservative groups
    (additionally unresolved/similar edges, used when assigning splits)."""
    conf, cons = UnionFind(), UnionFind()
    fam_first = {}
    for d in docs:
        c = d["canonical_document_id"]
        conf.find(c), cons.find(c)
        f = d["document_family_id"]
        if f in fam_first:
            conf.union(fam_first[f], c), cons.union(fam_first[f], c)
        else:
            fam_first[f] = c
    for p in pairs:
        a, b = p["pair"].split("|")
        if p["relation"] in CONFIRMED:
            conf.union(a, b), cons.union(a, b)
        elif p["relation"] in ("unresolved_relationship", "derived_duplicate", "same_template_different_content"):
            cons.union(a, b)
    def lab(uf, tag):
        roots = {}
        for d in docs:
            r = uf.find(d["canonical_document_id"])
            roots.setdefault(r, tag + "-" + sha256_bytes(r.encode())[:12])
        return {d["canonical_document_id"]: roots[uf.find(d["canonical_document_id"])] for d in docs}
    return {"confirmed": lab(conf, "grp"), "conservative": lab(cons, "cgrp")}


def status_axes(coverage: list[dict], required: tuple[str, ...], pair_stats: dict,
                annotation_overlap: dict | None = None) -> dict:
    """Separate status per axis. PASS is only possible with complete evidence."""
    missing = [c["label"] for c in coverage if c["state"] in ("MISSING", "EMPTY")]
    partial = [c["label"] for c in coverage if c["state"] == "PARTIAL"]
    have = {c["label"] for c in coverage}
    missing += [r for r in required if r not in have]
    cross = "UNKNOWN" if missing else ("PARTIAL" if partial or any(c.get("skipped_sealed") for c in coverage) else "PASS")
    if any(c.get("confirmed") for c in coverage):
        cross = "FAIL_CONFIRMED_OVERLAP_PRESENT"
    return {
        "internal_independence": "FAIL_UNRESOLVED" if pair_stats.get("unresolved") else "PASS",
        "cross_project_independence": cross,
        "upstream_dataset_overlap": "UNKNOWN",  # requires per-dataset lineage review
        "model_pretraining_contamination": "UNKNOWN",  # cannot be established by isolation
        "annotation_independence": "UNKNOWN" if annotation_overlap is None else annotation_overlap,
        "missing_references": sorted(set(missing)),
    }
