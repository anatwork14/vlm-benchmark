"""Geometric matching for crops, padding and screenshot-like copies, which global hashes miss.

ORB features propose a scale+translation alignment; the aligned overlap must then agree pixel-wise.
A hit is a SUSPECT (L2), never a confirmation: pages with identical layout can still agree.
Thresholds are fixed here, set before validation, and not tuned to release counts.
Fingerprint-only (opaque) inventories cannot be checked this way.
"""
from __future__ import annotations

import io
from functools import lru_cache

import cv2
import numpy as np
from PIL import Image

SIDE = 800          # long side used for features
FEATURES = 600
MIN_INLIERS = 20
MAX_ROTATION_DEG = 2.0
BLOCK = 8           # pixels of the half-resolution comparison image
DIFF_T = 28         # same grey-level limit as the thumbnail pixel check
MIN_OVERLAP = 0.6   # fraction of the SMALLER image that must lie inside the other
MIN_BLOCKS = 40
FLAT = 8            # grey-level standard deviation below which a block is blank

cv2.setNumThreads(1)


def features(source) -> dict:
    """source: bytes, path or PIL image -> {"gray", "xy", "des"}."""
    if isinstance(source, Image.Image):
        im = source.convert("L")
    else:
        with Image.open(io.BytesIO(source) if isinstance(source, bytes) else source) as f:
            im = f.convert("L")
    s = SIDE / max(im.size)
    if s < 1:
        im = im.resize((max(8, round(im.width * s)), max(8, round(im.height * s))), Image.Resampling.BOX)
    gray = np.asarray(im, dtype=np.uint8)
    orb = cv2.ORB_create(nfeatures=FEATURES, fastThreshold=10)
    kp, des = orb.detectAndCompute(gray, None)
    xy = np.float32([k.pt for k in kp]).reshape(-1, 2)
    return {"gray": gray, "xy": xy, "des": des}


def verify(a: dict, b: dict) -> dict | None:
    """None, or {"inliers", "scale", "overlap", "diff"} when b aligns onto a and the pixels agree."""
    if a["des"] is None or b["des"] is None or min(len(a["des"]), len(b["des"])) < MIN_INLIERS:
        return None
    m = cv2.BFMatcher(cv2.NORM_HAMMING).knnMatch(b["des"], a["des"], k=2)
    good = [p[0] for p in m if len(p) == 2 and p[0].distance < 0.8 * p[1].distance]
    if len(good) < MIN_INLIERS:
        return None
    src = b["xy"][[g.queryIdx for g in good]]
    dst = a["xy"][[g.trainIdx for g in good]]
    cv2.setRNGSeed(0)
    M, inl = cv2.estimateAffinePartial2D(src, dst, method=cv2.RANSAC, ransacReprojThreshold=3.0)
    if M is None or int(inl.sum()) < MIN_INLIERS:
        return None
    scale = float(np.hypot(M[0, 0], M[1, 0]))
    if not 0.1 <= scale <= 10 or abs(np.degrees(np.arctan2(M[1, 0], M[0, 0]))) > MAX_ROTATION_DEG:
        return None
    ga, gb = a["gray"], b["gray"]
    h, w = ga.shape
    warped = cv2.warpAffine(gb, M, (w, h), flags=cv2.INTER_LINEAR if scale >= 1 else cv2.INTER_AREA)
    mask = cv2.warpAffine(np.full(gb.shape, 255, np.uint8), M, (w, h), flags=cv2.INTER_NEAREST)
    inside = mask > 0
    overlap = float(inside.sum() / min(h * w, gb.size * scale * scale))
    if overlap < MIN_OVERLAP:
        return None
    # compare at half resolution: the two paths resample thin strokes differently (warping does not area-average)
    half = lambda x: cv2.resize(cv2.GaussianBlur(x, (5, 5), 0), (w // 2, h // 2), interpolation=cv2.INTER_AREA)
    d = cv2.absdiff(half(ga), half(warped)).astype(np.float32)
    inside = cv2.resize(mask, (w // 2, h // 2), interpolation=cv2.INTER_AREA) == 255
    H, W = d.shape[0] // BLOCK * BLOCK, d.shape[1] // BLOCK * BLOCK
    split = lambda x: x[:H, :W].reshape(H // BLOCK, BLOCK, W // BLOCK, BLOCK)
    blocks = split(d).mean(axis=(1, 3))
    # only blocks with content on BOTH sides are evidence: blank paper agrees with anything, and a padded
    # border is blank over the original's content
    textured = lambda x: split(half(x).astype(np.float32)).std(axis=(1, 3)) > FLAT
    full = split(inside).all(axis=(1, 3)) & textured(ga) & textured(warped)
    if int(full.sum()) < MIN_BLOCKS:
        return None
    diff = float(np.percentile(blocks[full], 98))
    if diff >= DIFF_T:
        return None
    return {"inliers": int(inl.sum()), "scale": round(scale, 3), "overlap": round(min(overlap, 1.0), 3), "diff": round(diff, 1)}


class Index:
    """Retrieval over all reference descriptors (LSH), then ``verify`` on the best-voted images.
    Only descriptors stay in memory; images are reloaded to verify."""

    def __init__(self, paths: list[str]):
        self.paths, des = [], []
        for p in paths:
            d = features(p)["des"]
            if d is not None and len(d) >= MIN_INLIERS:
                self.paths.append(p)
                des.append(d[::2].copy())  # half the descriptors are enough to retrieve
        cv2.setRNGSeed(0)
        self.flann = cv2.FlannBasedMatcher(dict(algorithm=6, table_number=6, key_size=18, multi_probe_level=1),
                                           dict(checks=32))
        if des:
            self.flann.add(des)
            self.flann.train()
        self._load = lru_cache(maxsize=256)(features)

    def query(self, source, top: int = 25) -> list[dict]:
        a = features(source)
        if a["des"] is None or not self.paths:
            return []
        votes: dict[int, int] = {}
        for pair in self.flann.knnMatch(a["des"], k=4):
            for i in {m.imgIdx for m in pair if m.distance <= 64}:
                votes[i] = votes.get(i, 0) + 1
        best = sorted((i for i, v in votes.items() if v >= MIN_INLIERS // 2), key=lambda i: (-votes[i], self.paths[i]))[:top]
        out = []
        for i in best:
            r = verify(a, self._load(self.paths[i]))
            if r:
                out.append({"reference": self.paths[i], **r})
        return out
