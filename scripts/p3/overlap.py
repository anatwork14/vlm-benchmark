"""Overlap detector v2 (P3.3). ``geomatch.py`` is the P3.2 baseline and is kept unchanged.

Diagnosis of the baseline (``diagnose_screen.py``): true references were lost in retrieval, not in
verification (approximate search dropped matches, borders changed the feature scale, and near-identical
reference images crowded each other out of the neighbour lists). Hence:

1. exact identity (file and decoded-pixel SHA-256);
2. global pHash + dHash on the border-trimmed image (also covers images with few local features);
3. local retrieval: ORB on the border-trimmed image, each distinct descriptor stored once with every image
   holding it, exact-Hamming IVF search;
4. geometric verification (affine, bounded rotation and aspect change) with a gain/offset-fitted pixel check;
5. classification: confirmed / probable / ambiguous / distinct / insufficient_evidence.

Thresholds come from ``data/p3/overlap_thresholds.json``, fitted on calibration controls only.
"""
from __future__ import annotations

import io
from functools import lru_cache
from multiprocessing import get_context
from pathlib import Path

import cv2
import faiss
import numpy as np
from PIL import Image

from .common import hamming_hex, image_fingerprint, read_json

VERSION = "overlap-v2.1"
THRESHOLDS = Path("data/p3/overlap_thresholds.json")
SIDE, FEATURES = 800, 600     # reference bank and first-pass features
QUERY_FEATURES = 1500         # retrieval query, native scale
DENSE_FEATURES, DENSE_TOP = 3000, 15  # second pass: only when the first finds nothing, most-voted candidates only
REDUCED = 0.6
MIN_DES = 12                  # fewer query descriptors than this: local evidence is not possible
MIN_GEOM = 12                 # inliers needed to report any geometry
MAX_ROTATION_DEG, MAX_ASPECT = 10.0, 1.4
BLOCK, FLAT, BLOCK_T = 8, 8, 28
NCC_T = 0.7                   # block correlation counted as "same content"
MATCH_HAMMING = 64
K_NEIGHBOURS = 16
TOP_VOTES, MIN_VOTES = 60, 4  # retrieval cut (development probes: true source in the top 50)
MAX_CANDIDATES = 100
HASH_BITS = 10

cv2.setNumThreads(1)


def open_image(source) -> Image.Image:
    if isinstance(source, Image.Image):
        return source
    with Image.open(io.BytesIO(source) if isinstance(source, bytes) else source) as f:
        f.load()
        return f.convert("RGB")


def trim(gray: Image.Image, tol: int = 12) -> Image.Image:
    """Remove a uniform border (padding, page margin), judged against the median of the outer pixels."""
    a = np.asarray(gray, dtype=np.int16)
    edge = np.concatenate([a[0], a[-1], a[:, 0], a[:, -1]])
    content = np.abs(a - int(np.median(edge))) > tol
    rows, cols = np.where(content.mean(1) > 0.002)[0], np.where(content.mean(0) > 0.002)[0]
    if len(rows) < 16 or len(cols) < 16:
        return gray
    return gray.crop((int(cols[0]), int(rows[0]), int(cols[-1]) + 1, int(rows[-1]) + 1))


def _hashes(gray: np.ndarray) -> tuple[int, int]:
    d = cv2.resize(gray, (9, 8), interpolation=cv2.INTER_AREA)
    dh = np.packbits((d[:, 1:] > d[:, :-1]).ravel())
    low = cv2.dct(cv2.resize(gray, (32, 32), interpolation=cv2.INTER_AREA).astype(np.float32))[:8, :8].ravel()
    ph = np.packbits(low > np.median(low[1:]))
    return int.from_bytes(ph.tobytes(), "big"), int.from_bytes(dh.tobytes(), "big")


def features(source, scale: str = "native", n: int = FEATURES) -> dict:
    """scale: "native" (long side capped at SIDE), "enlarged" (a small image scaled up: downsampled or cropped
    copies otherwise yield too few features) or "reduced" (a crop of a page larger than SIDE sits at a larger
    scale than the same content in the capped reference)."""
    im = trim(open_image(source).convert("L"))
    s = min(1.0, SIDE / max(im.size))
    s = SIDE / max(im.size) if scale == "enlarged" else s * REDUCED if scale == "reduced" else s
    if s != 1:
        im = im.resize((max(8, round(im.width * s)), max(8, round(im.height * s))),
                       Image.Resampling.BOX if s < 1 else Image.Resampling.BICUBIC)
    gray = np.asarray(im, dtype=np.uint8)
    kp, des = cv2.ORB_create(nfeatures=n, fastThreshold=10).detectAndCompute(gray, None)
    ph, dh = _hashes(gray)
    return {"gray": gray, "xy": np.float32([k.pt for k in kp]).reshape(-1, 2),
            "des": des if des is not None else np.zeros((0, 32), np.uint8), "phash": ph, "dhash": dh}


def verify(q: dict, r: dict) -> dict | None:
    """Metrics of aligning reference ``r`` onto query ``q``, or None when there is no plausible geometry."""
    if min(len(q["des"]), len(r["des"])) < MIN_GEOM:
        return None
    m = cv2.BFMatcher(cv2.NORM_HAMMING).knnMatch(r["des"], q["des"], k=2)
    good = [p[0] for p in m if len(p) == 2 and p[0].distance < 0.85 * p[1].distance]
    if len(good) < MIN_GEOM:
        return None
    src = r["xy"][[g.queryIdx for g in good]]
    dst = q["xy"][[g.trainIdx for g in good]]
    cv2.setRNGSeed(0)
    M, inl = cv2.estimateAffine2D(src, dst, method=cv2.RANSAC, ransacReprojThreshold=3.0)
    if M is None or int(inl.sum()) < MIN_GEOM:
        return None
    u, sv, vt = np.linalg.svd(M[:, :2])
    rot = u @ vt
    angle = float(abs(np.degrees(np.arctan2(rot[1, 0], rot[0, 0]))))
    if np.linalg.det(M[:, :2]) <= 0 or not 0.1 <= sv[1] <= sv[0] <= 10 or sv[0] / sv[1] > MAX_ASPECT or angle > MAX_ROTATION_DEG:
        return None
    ga, gb = q["gray"], r["gray"]
    h, w = ga.shape
    warped = cv2.warpAffine(gb, M, (w, h), flags=cv2.INTER_LINEAR if sv[1] >= 1 else cv2.INTER_AREA)
    mask = cv2.warpAffine(np.full(gb.shape, 255, np.uint8), M, (w, h), flags=cv2.INTER_NEAREST)
    overlap = float((mask > 0).sum() / max(1.0, min(h * w, gb.size * sv[0] * sv[1])))
    size = (max(1, w // 2), max(1, h // 2))
    half = lambda x: cv2.resize(cv2.GaussianBlur(x, (5, 5), 0), size, interpolation=cv2.INTER_AREA).astype(np.float32)
    a, b = half(ga), half(warped)
    H, W = a.shape[0] // BLOCK * BLOCK, a.shape[1] // BLOCK * BLOCK
    split = lambda x: x[:H, :W].reshape(H // BLOCK, BLOCK, W // BLOCK, BLOCK)
    inside = cv2.resize(mask, size, interpolation=cv2.INTER_AREA) == 255
    full = split(inside).all(axis=(1, 3)) & (split(a).std(axis=(1, 3)) > FLAT) & (split(b).std(axis=(1, 3)) > FLAT)
    out = {"inliers": int(inl.sum()), "overlap": round(min(overlap, 1.0), 3), "blocks": int(full.sum()),
           "rotation": round(angle, 2), "scale": round(float(np.sqrt(sv[0] * sv[1])), 3),
           "p98": 255.0, "max": 255.0, "bad": 1.0, "agree": 0.0, "n_agree": 0}
    if out["blocks"]:
        x, y = split(b).transpose(0, 2, 1, 3)[full], split(a).transpose(0, 2, 1, 3)[full]
        # brightness/contrast fit: reference grey = gain * candidate grey + offset
        gain = float(np.clip(((x - x.mean()) * (y - y.mean())).mean() / max(float(x.var()), 1e-6), 0.6, 1.6))
        offset = float(np.clip(y.mean() - gain * x.mean(), -60, 60))
        d = np.abs(y - (gain * x + offset)).mean(axis=(1, 2))
        out.update(p98=round(float(np.percentile(d, 98)), 1), max=round(float(d.max()), 1),
                   bad=round(float((d >= BLOCK_T).mean()), 4))
        # content agreement: per-block correlation, which changed text breaks even when its mean grey does not
        x0 = x - x.mean(axis=(1, 2), keepdims=True)
        y0 = y - y.mean(axis=(1, 2), keepdims=True)
        ncc = (x0 * y0).sum(axis=(1, 2)) / np.sqrt((x0 ** 2).sum(axis=(1, 2)) * (y0 ** 2).sum(axis=(1, 2)))
        good = ncc >= NCC_T
        out.update(agree=round(float(good.mean()), 4), n_agree=int(good.sum()))
    return out


def best_of(metrics: list[dict | None]) -> dict | None:
    got = [m for m in metrics if m]
    return max(got, key=lambda m: (m["n_agree"] >= 8, m["agree"], m["inliers"])) if got else None


def classify(m: dict | None, exact: bool, t: dict) -> str | None:
    """"confirmed" | "probable" | "ambiguous" | None (this pair is not evidence of overlap)."""
    if exact:
        return "confirmed"
    if not m:
        return None
    if m.get("hash"):
        return "ambiguous"
    if m["inliers"] < t["min_inliers"] or m["agree"] < t["min_agree"] or m["n_agree"] < t["min_agree_blocks"]:
        return None
    if (m["agree"] >= t["confirmed_agree"] and m["p98"] < t["confirmed_p98"] and m["max"] < t["confirmed_max"]
            and m["blocks"] >= t["min_blocks"]):
        return "confirmed"
    return "probable" if m["agree"] >= t["probable_agree"] else "ambiguous"


def load_thresholds() -> dict:
    return read_json(THRESHOLDS)["thresholds"]


class Index:
    """References held as descriptors and hashes; grey images are recomputed on demand (bounded cache)."""

    def __init__(self, paths: list[str], workers: int = 4, cache: int = 160, nlist: int = 1024):
        with get_context("fork").Pool(workers) as pool:
            rows = pool.map(_reference, paths, chunksize=16)
        self.unreadable = [p for p, r in zip(paths, rows) if r is None]
        self.paths = [p for p, r in zip(paths, rows) if r is not None]
        rows = [r for r in rows if r is not None]
        self.file_sha = [r[0] for r in rows]
        self.pixel_sha = [r[1] for r in rows]
        self.phash = np.array([r[2] for r in rows], dtype=np.uint64)
        self.dhash = np.array([r[3] for r in rows], dtype=np.uint64)
        counts = [len(r[4]) for r in rows]
        x = np.concatenate([r[4] for r in rows]) if rows else np.zeros((0, 32), np.uint8)
        del rows
        owner = np.repeat(np.arange(len(counts), dtype=np.int32), counts)
        keys = x.view([("k", "V32")]).ravel()
        order = np.argsort(keys, kind="stable")
        keys = keys[order]
        start = np.flatnonzero(np.r_[True, keys[1:] != keys[:-1]]) if len(keys) else np.zeros(0, int)
        unique = x[order[start]]
        self.post, self.start = owner[order], np.r_[start, len(order)]
        del x, keys
        n = min(nlist, max(1, len(unique) // 40))
        faiss.omp_set_num_threads(1)
        self._quantizer = faiss.IndexBinaryFlat(256)
        self.ivf = faiss.IndexBinaryIVF(self._quantizer, 256, n)
        if len(unique):
            self.ivf.train(unique[:: max(1, len(unique) // (256 * n))])
            self.ivf.add(unique)
        self.ivf.nprobe = min(48, n)
        self._load = lru_cache(maxsize=cache)(features)
        self._dense = lru_cache(maxsize=cache // 4)(lambda p: features(p, n=DENSE_FEATURES))

    def retrieve(self, q: dict) -> tuple[list[int], np.ndarray]:
        """(candidate reference indices, votes per reference): local votes, then global-hash neighbours."""
        votes = np.zeros(len(self.paths), np.int32)
        if len(q["des"]) and self.ivf.ntotal:
            dist, ids = self.ivf.search(q["des"], K_NEIGHBOURS)
            for d, i in zip(dist, ids):
                i = i[(d <= MATCH_HAMMING) & (i >= 0)]
                if len(i):  # one vote per query descriptor per image
                    votes[np.unique(np.concatenate([self.post[self.start[j]:self.start[j + 1]] for j in i]))] += 1
        order = np.lexsort((np.arange(len(votes)), -votes))
        cut = max(MIN_VOTES, votes[order[min(TOP_VOTES, len(order)) - 1]]) if len(order) else 0
        picked = [int(i) for i in order[:MAX_CANDIDATES] if votes[i] >= cut]
        near = np.flatnonzero((_popcount(self.phash ^ np.uint64(q["phash"])) <= HASH_BITS)
                              & (_popcount(self.dhash ^ np.uint64(q["dhash"])) <= HASH_BITS))
        have = set(picked)
        picked += [int(i) for i in near[:MAX_CANDIDATES] if int(i) not in have]
        return picked, votes

    def screen(self, source, file_sha: str | None = None, pixel_sha: str | None = None,
               skip: frozenset = frozenset()) -> dict:
        """Every reference with any evidence, with its metrics. ``skip``: reference indices to leave out."""
        im = open_image(source)
        long = max(trim(im.convert("L")).size)
        scales = ["native", "enlarged" if long < SIDE else "reduced"] + (["reduced"] if long < SIDE else [])
        variants = [features(im, s) for s in scales]
        q = variants[0]
        picked, votes = [], np.zeros(len(self.paths), np.int32)
        for v in [features(im, n=QUERY_FEATURES)] + variants[1:]:
            got, n = self.retrieve(v)
            have = set(picked)
            picked += [i for i in got if i not in have]
            votes = np.maximum(votes, n)
        exact = {i for i in range(len(self.paths))
                 if (file_sha and self.file_sha[i] == file_sha) or (pixel_sha and self.pixel_sha[i] == pixel_sha)}
        found: dict[int, dict | None] = {}
        for i in sorted(exact | set(picked)):
            if i in skip:
                continue
            m = None
            if i not in exact:
                try:
                    ref = self._load(self.paths[i])
                except OSError:
                    continue
                m = best_of([verify(v, ref) for v in variants])
                if m is None:
                    p = int(_popcount(self.phash[i:i + 1] ^ np.uint64(q["phash"]))[0])
                    d = int(_popcount(self.dhash[i:i + 1] ^ np.uint64(q["dhash"]))[0])
                    if p <= 6 and d <= 6 and len(q["des"]) < MIN_DES:
                        m = {"hash": True, "phash_bits": p, "dhash_bits": d}
            found[i] = m
        if not exact and not any(m and not m.get("hash") and m["agree"] >= 0.5 and m["n_agree"] >= 8 for m in found.values()):
            dense = [features(im, s, DENSE_FEATURES) for s in scales]
            for i in sorted((i for i in found), key=lambda i: (-votes[i], i))[:DENSE_TOP]:
                try:
                    ref = self._dense(self.paths[i])
                except OSError:
                    continue
                found[i] = best_of([found[i] if found[i] and not found[i].get("hash") else None]
                                   + [verify(v, ref) for v in dense]) or found[i]
        hits = [{"index": i, "exact": i in exact, "votes": int(votes[i]), "metrics": m}
                for i, m in found.items() if i in exact or m]
        return {"descriptors": len(q["des"]), "candidates": picked, "hits": hits}


RANK = {"confirmed": 3, "probable": 2, "ambiguous": 1}


def decide(result: dict, thresholds: dict) -> tuple[str, list[dict]]:
    """(status, hits that count), strongest first."""
    out = []
    for h in result["hits"]:
        c = classify(h["metrics"], h["exact"], thresholds)
        if c:
            out.append(dict(h, decision=c))
    out.sort(key=lambda h: (-RANK[h["decision"]], -(h["metrics"] or {}).get("inliers", 10**6), h["index"]))
    if out:
        return out[0]["decision"], out
    return ("insufficient_evidence" if result["descriptors"] < MIN_DES else "distinct"), []


def _popcount(x: np.ndarray) -> np.ndarray:
    return np.unpackbits(x.astype(">u8").view(np.uint8).reshape(-1, 8), axis=1).sum(axis=1)


def _reference(path: str):
    try:
        raw = Path(path).read_bytes()
        fp = image_fingerprint(raw)
        f = features(raw)
    except OSError:
        return None
    return fp["file_sha256"], fp["pixel_sha256"], f["phash"], f["dhash"], f["des"]
