"""P1.2 dataset qualification, audit, and candidate manifest builder.

Reads the existing private P1 review packets and local TSV cache without
downloading any data or modifying original review files. Writes private
candidate manifests and sanitized aggregate reports to a separate directory.
"""

from __future__ import annotations

import argparse
import base64
import csv
import hashlib
import io
import json
import math
import os
import re
import tempfile
import unicodedata
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
from hashlib import sha256
from pathlib import Path

import numpy as np
from PIL import Image

from docfaith.demo import write
from docfaith.evaluate import check_box
from docfaith.metrics import iou, nfc, parse

REVIEW_ROOT = Path("private/p1/review-v1")
CACHE_ROOT = Path("private/p1/cache")
OUT_ROOT = Path("private/p1/qualified-v1")

USAGE_RESTRICTIONS = {
    "vietfin": "non_commercial_research_review_required",
    "sroie": "non_commercial_research_review_required",
    "mmdoc": "non_commercial_research_review_required",
}

# Vietnamese-specific diacritic letters (beyond plain ASCII).
VI_DIACRITIC_RE = re.compile(
    r"[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩ"
    r"òóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ"
    r"ÀÁẠẢÃÂẦẤẬẨẪĂẰẮẶẲẴÈÉẸẺẼÊỀẾỆỂỄÌÍỊỈĨ"
    r"ÒÓỌỎÕÔỒỐỘỔỖƠỜỚỢỞỠÙÚỤỦŨƯỪỨỰỬỮỲÝỴỶỸĐ]"
)
ASCII_LETTER_RE = re.compile(r"[A-Za-z]")
DIGIT_RE = re.compile(r"\d")
CONTROL_CHAR_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
ZERO_WIDTH_RE = re.compile(r"[\u200b\u200c\u200d\ufeff]")

# Numeric / financial value pattern (supports Vietnamese dot/comma separators,
# parenthesized negatives, percentages, and currency markers).
NUMERIC_TOKEN_RE = re.compile(
    r"^\s*[\(\+\-]?\s*(?:RM|VND|USD|\$|₫|đ)?\s*\d[\d\.,\s]*(?:%|\))?\s*$",
    re.IGNORECASE,
)

# PII screening regexes (flagging only; never used to claim PII absence).
PII_PATTERNS = {
    "email": re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b"),
    "phone": re.compile(
        r"(?<!\d)(?:\+?\d{1,3}[\s\-]?)?(?:\(0?\d{1,4}\)[\s\-]?)?\d{2,4}[\s\-]\d{3,4}[\s\-]\d{3,4}(?!\d)"
    ),
    "url": re.compile(r"\bhttps?://[^\s]+|\bwww\.[^\s]+", re.IGNORECASE),
    "tax_or_reg_id": re.compile(
        r"\b(?:MST|Mã số thuế|GST|SST|TIN|ROC|REG\.?\s*NO\.?|CO\.?\s*NO\.?)\s*[:#]?\s*[A-Z0-9\-]{5,}",
        re.IGNORECASE,
    ),
    "long_digit_seq": re.compile(r"(?<!\d)\d{10,16}(?!\d)"),
}

# Date parsing patterns for SROIE normalization.
MONTH_MAP = {
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}


def file_sha256(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def load_jsonl(path: Path) -> list[dict]:
    lines = path.read_text(encoding="utf8").splitlines()
    return [parse(line) for line in lines if line.strip()]


def write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf8",
    )


def compute_hashes_from_bytes(raw: bytes) -> dict:
    """Decode image bytes and return integrity metadata plus aHash/dHash."""
    with Image.open(io.BytesIO(raw)) as im:
        im.load()
        size = im.size
        fmt = im.format
        mode = im.mode
        rgb = im.convert("RGB")
        pixel_sha = sha256(str(size).encode() + rgb.tobytes()).hexdigest()
        gray = rgb.convert("L")

        # 8x8 average hash (aHash)
        small_a = np.asarray(gray.resize((8, 8), Image.Resampling.BILINEAR), dtype=np.float32)
        ahash_bits = (small_a >= small_a.mean()).flatten()

        # 9x8 difference hash (dHash)
        small_d = np.asarray(gray.resize((9, 8), Image.Resampling.BILINEAR), dtype=np.float32)
        dhash_bits = (small_d[:, 1:] > small_d[:, :-1]).flatten()

        def bits_to_hex(bits: np.ndarray) -> str:
            val = 0
            for b in bits:
                val = (val << 1) | int(bool(b))
            return f"{val:016x}"

        return {
            "width": size[0],
            "height": size[1],
            "format": fmt,
            "mode": mode,
            "file_bytes": len(raw),
            "image_sha256": sha256(raw).hexdigest(),
            "pixel_sha256": pixel_sha,
            "ahash": bits_to_hex(ahash_bits),
            "dhash": bits_to_hex(dhash_bits),
        }


def hamming_hex(h1: str, h2: str) -> int:
    return (int(h1, 16) ^ int(h2, 16)).bit_count()


def detect_language(text: str) -> str:
    """Heuristic script/diacritic language label (not human-verified)."""
    if not text or not text.strip():
        return "unknown"
    vi_chars = len(VI_DIACRITIC_RE.findall(text))
    ascii_letters = len(ASCII_LETTER_RE.findall(text))
    if vi_chars >= 2:
        return "vi"
    if vi_chars == 1 and ascii_letters > 0:
        return "vi"
    if ascii_letters > 0:
        return "en"
    if DIGIT_RE.search(text):
        return "numeric_or_symbol"
    return "unknown"


def check_unicode_issues(texts: list[str]) -> dict:
    non_nfc = 0
    control_chars = 0
    zero_width = 0
    vi_diacritic_strings = 0
    for t in texts:
        if not isinstance(t, str):
            continue
        if t != nfc(t):
            non_nfc += 1
        if CONTROL_CHAR_RE.search(t):
            control_chars += 1
        if ZERO_WIDTH_RE.search(t):
            zero_width += 1
        if VI_DIACRITIC_RE.search(t):
            vi_diacritic_strings += 1
    return {
        "total_strings": len(texts),
        "non_nfc_count": non_nfc,
        "control_char_count": control_chars,
        "zero_width_count": zero_width,
        "vi_diacritic_strings": vi_diacritic_strings,
    }


def scan_pii(texts: list[str]) -> dict[str, int]:
    """Return counts of regex pattern hits per PII category."""
    counts: dict[str, int] = {}
    for cat, pat in PII_PATTERNS.items():
        hits = 0
        for t in texts:
            if isinstance(t, str):
                hits += len(pat.findall(t))
        if hits:
            counts[cat] = hits
    return counts


def normalize_text(text: str) -> str:
    """NFC + casefold + collapse whitespace."""
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


def normalize_alnum(text: str) -> str:
    """Aggressive normalized form keeping only alphanumeric chars and single spaces."""
    s = unicodedata.normalize("NFC", text).casefold()
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    return " ".join(s.split())


def is_numeric_value(text: str) -> bool:
    if not isinstance(text, str) or not DIGIT_RE.search(text):
        return False
    return bool(NUMERIC_TOKEN_RE.match(text))


def normalize_numeric_key(text: str) -> str:
    """Canonical string for grouping repeated numeric strings (keeps value)."""
    return re.sub(r"\s+", "", unicodedata.normalize("NFC", text).strip())


def parse_date_tuple(text: str) -> tuple[int, int, int] | None:
    """Best-effort parse to (year, month, day) for evidence matching only."""
    s = unicodedata.normalize("NFC", text).strip()
    # YYYY-MM-DD or YYYY/MM/DD
    m = re.fullmatch(r"(\d{4})[/\-\.](\d{1,2})[/\-\.](\d{1,2})", s)
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if 1 <= mo <= 12 and 1 <= d <= 31:
            return (y, mo, d)
    # DD/MM/YYYY or DD-MM-YY or DD.MM.YYYY
    m = re.fullmatch(r"(\d{1,2})[/\-\.](\d{1,2})[/\-\.](\d{2,4})", s)
    if m:
        d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if y < 100:
            y += 2000 if y < 70 else 1900
        if 1 <= mo <= 12 and 1 <= d <= 31:
            return (y, mo, d)
    # DD MMM YYYY or DD MMM YY
    m = re.fullmatch(r"(\d{1,2})[\s\-/\.]+([A-Za-z]+)[\s\-/\.]+(\d{2,4})", s)
    if m and m.group(2).lower() in MONTH_MAP:
        d = int(m.group(1))
        mo = MONTH_MAP[m.group(2).lower()]
        y = int(m.group(3))
        if y < 100:
            y += 2000 if y < 70 else 1900
        if 1 <= d <= 31:
            return (y, mo, d)
    # YYYY MMM DD
    m = re.fullmatch(r"(\d{4})[\s\-/\.]+([A-Za-z]+)[\s\-/\.]+(\d{1,2})", s)
    if m and m.group(2).lower() in MONTH_MAP:
        y = int(m.group(1))
        mo = MONTH_MAP[m.group(2).lower()]
        d = int(m.group(3))
        if 1 <= d <= 31:
            return (y, mo, d)
    return None


def parse_currency_decimal(text: str) -> Decimal | None:
    """Best-effort currency parse to Decimal for SROIE evidence matching only."""
    s = unicodedata.normalize("NFC", text).strip()
    s = re.sub(r"(?i)(?:rm|myr|usd|vnd|\$|₫)", "", s).strip()
    s = s.replace(" ", "")
    if not s or not re.fullmatch(r"[\+\-]?\d[\d,\.]*", s):
        return None
    if "," in s and "." in s:
        if s.rfind(".") > s.rfind(","):
            s = s.replace(",", "")
        else:
            s = s.replace(".", "").replace(",", ".")
    elif "," in s:
        parts = s.split(",")
        if len(parts) == 2 and len(parts[1]) in (1, 2):
            s = s.replace(",", ".")
        else:
            s = s.replace(",", "")
    try:
        return Decimal(s)
    except InvalidOperation:
        return None


def union_bbox(bboxes: list[list[int | float]]) -> list[int | float] | None:
    if not bboxes:
        return None
    return [
        min(b[0] for b in bboxes),
        min(b[1] for b in bboxes),
        max(b[2] for b in bboxes),
        max(b[3] for b in bboxes),
    ]


def analyze_boxes(bboxes: list[list], width: int, height: int) -> dict:
    """Validate bounds and count high-overlap pairs within one document."""
    invalid = 0
    valid_boxes = []
    for b in bboxes:
        if check_box(b, width, height):
            valid_boxes.append(b)
        else:
            invalid += 1
    overlap_pairs_gt_05 = 0
    n = len(valid_boxes)
    # Fast bbox rejection before exact IoU.
    for i in range(n):
        bi = valid_boxes[i]
        for j in range(i + 1, n):
            bj = valid_boxes[j]
            if bi[2] <= bj[0] or bj[2] <= bi[0] or bi[3] <= bj[1] or bj[3] <= bi[1]:
                continue
            if iou(bi, bj) > 0.5:
                overlap_pairs_gt_05 += 1
    return {
        "total_boxes": len(bboxes),
        "valid_boxes": len(valid_boxes),
        "invalid_boxes": invalid,
        "overlap_pairs_iou_gt_05": overlap_pairs_gt_05,
    }


def parse_vietfin_period(source_id: str) -> str:
    """Extract reporting period token (e.g. Q2_2023 or CN_2024) from source_id."""
    stem = source_id.split("/")[-1]
    parts = stem.split("_")
    if len(parts) >= 3:
        return f"{parts[1]}_{parts[2]}"
    return "unknown"


def match_sroie_entity(field: str, value: str, regions: list[dict]) -> dict:
    """Match a single SROIE entity value against OCR regions.

    Never mutates or verifies ground truth; returns explicit match_type and
    evidence_status so fuzzy/multi/ambiguous matches stay distinguishable.
    """
    raw_val = value
    norm_val = normalize_text(raw_val)
    alnum_val = normalize_alnum(raw_val)

    # 1. Exact single-region match
    exact_hits = [i for i, r in enumerate(regions) if r["text"] == raw_val]
    if len(exact_hits) == 1:
        idx = exact_hits[0]
        return _sroie_result(
            field, "exact_single", "candidate_exact", exact_hits, regions
        )
    if len(exact_hits) > 1:
        return _sroie_result(
            field, "ambiguous", "ambiguous", exact_hits, regions,
            note="multiple_exact_single_matches",
        )

    # 2. Normalized single-region match (NFC, casefold, whitespace)
    norm_hits = [
        i for i, r in enumerate(regions) if normalize_text(r["text"]) == norm_val
    ]
    if len(norm_hits) == 1:
        return _sroie_result(
            field, "normalized_single", "candidate_normalized", norm_hits, regions
        )
    if len(norm_hits) > 1:
        return _sroie_result(
            field, "ambiguous", "ambiguous", norm_hits, regions,
            note="multiple_normalized_single_matches",
        )

    # 3. Date-normalized single-region match
    if field == "date":
        target_date = parse_date_tuple(raw_val)
        if target_date is not None:
            date_hits = [
                i
                for i, r in enumerate(regions)
                if parse_date_tuple(r["text"]) == target_date
            ]
            if len(date_hits) == 1:
                return _sroie_result(
                    field, "date_normalized", "candidate_normalized", date_hits, regions
                )
            if len(date_hits) > 1:
                return _sroie_result(
                    field, "ambiguous", "ambiguous", date_hits, regions,
                    note="multiple_date_normalized_matches",
                )
            # Also check substring date tokens inside a region (e.g. "Date: 12/03/2018")
            sub_hits = []
            for i, r in enumerate(regions):
                for tok in re.findall(
                    r"\d{1,4}[/\-\.\s]+(?:[A-Za-z]+|\d{1,2})[/\-\.\s]+\d{2,4}",
                    r["text"],
                ):
                    if parse_date_tuple(tok) == target_date:
                        sub_hits.append(i)
                        break
            if len(sub_hits) == 1:
                return _sroie_result(
                    field, "date_normalized", "candidate_normalized", sub_hits, regions,
                    note="substring_date_token",
                )
            if len(sub_hits) > 1:
                return _sroie_result(
                    field, "ambiguous", "ambiguous", sub_hits, regions,
                    note="multiple_substring_date_matches",
                )

    # 4. Currency-normalized single-region match
    if field == "total":
        target_dec = parse_currency_decimal(raw_val)
        if target_dec is not None:
            cur_hits = [
                i
                for i, r in enumerate(regions)
                if parse_currency_decimal(r["text"]) == target_dec
            ]
            if len(cur_hits) == 1:
                return _sroie_result(
                    field, "currency_normalized", "candidate_normalized", cur_hits, regions
                )
            if len(cur_hits) > 1:
                return _sroie_result(
                    field, "ambiguous", "ambiguous", cur_hits, regions,
                    note="multiple_currency_normalized_matches",
                )

    # 5. Alnum single-region match (punctuation/spacing differences)
    if alnum_val:
        alnum_hits = [
            i for i, r in enumerate(regions) if normalize_alnum(r["text"]) == alnum_val
        ]
        if len(alnum_hits) == 1:
            return _sroie_result(
                field, "normalized_single", "candidate_normalized", alnum_hits, regions,
                note="alnum_normalized",
            )
        if len(alnum_hits) > 1:
            return _sroie_result(
                field, "ambiguous", "ambiguous", alnum_hits, regions,
                note="multiple_alnum_single_matches",
            )

    # 6. Multi-region contiguous exact or normalized match (handles multi-line
    # addresses and multi-word company names split across OCR boxes)
    n = len(regions)
    norm_regs = [normalize_text(r["text"]) for r in regions]
    alnum_regs = [normalize_alnum(r["text"]) for r in regions]

    exact_windows = []
    norm_windows = []
    alnum_windows = []
    max_span = min(30, n)
    for start in range(n):
        acc_raw = []
        acc_norm = []
        acc_alnum = []
        for end in range(start, min(n, start + max_span)):
            acc_raw.append(regions[end]["text"])
            acc_norm.append(norm_regs[end])
            acc_alnum.append(alnum_regs[end])
            if end == start:
                continue
            joined_raw = " ".join(acc_raw)
            if joined_raw == raw_val:
                exact_windows.append(list(range(start, end + 1)))
            joined_norm = " ".join(acc_norm)
            if joined_norm == norm_val:
                norm_windows.append(list(range(start, end + 1)))
            if alnum_val:
                joined_alnum = " ".join(x for x in acc_alnum if x)
                if joined_alnum == alnum_val:
                    alnum_windows.append(list(range(start, end + 1)))
            if len(joined_norm) > len(norm_val) + 20:
                break

    if len(exact_windows) == 1:
        return _sroie_result(
            field, "exact_multi", "candidate_multi", exact_windows[0], regions
        )
    if len(exact_windows) > 1:
        return _sroie_result(
            field, "ambiguous", "ambiguous",
            sorted({i for w in exact_windows for i in w}), regions,
            note="multiple_exact_multi_windows",
        )
    if len(norm_windows) == 1:
        return _sroie_result(
            field, "normalized_multi", "candidate_multi", norm_windows[0], regions
        )
    if len(norm_windows) > 1:
        return _sroie_result(
            field, "ambiguous", "ambiguous",
            sorted({i for w in norm_windows for i in w}), regions,
            note="multiple_normalized_multi_windows",
        )
    if len(alnum_windows) == 1:
        return _sroie_result(
            field, "normalized_multi", "candidate_multi", alnum_windows[0], regions,
            note="alnum_multi_region",
        )
    if len(alnum_windows) > 1:
        return _sroie_result(
            field, "ambiguous", "ambiguous",
            sorted({i for w in alnum_windows for i in w}), regions,
            note="multiple_alnum_multi_windows",
        )

    # 7. Contiguous normalized token-stream matching (handles line wraps,
    # punctuation split across OCR boxes, and >12-word multi-line addresses)
    if field in ("address", "company") and alnum_val:
        target_tokens = alnum_val.split()
        if len(target_tokens) >= 2:
            stream_toks: list[str] = []
            stream_reg: list[int] = []
            for i, ar in enumerate(alnum_regs):
                for tok in ar.split():
                    stream_toks.append(tok)
                    stream_reg.append(i)
            tlen = len(target_tokens)
            stream_hits: list[list[int]] = []
            for s in range(len(stream_toks) - tlen + 1):
                if stream_toks[s : s + tlen] == target_tokens:
                    idxs = sorted(set(stream_reg[s : s + tlen]))
                    stream_hits.append(idxs)
            if len(stream_hits) == 1:
                note = (
                    "multiline_address_token_stream"
                    if field == "address"
                    else "company_token_stream"
                )
                return _sroie_result(
                    field, "normalized_multi", "candidate_multi",
                    stream_hits[0], regions, note=note,
                )
            if len(stream_hits) > 1:
                return _sroie_result(
                    field, "ambiguous", "ambiguous",
                    sorted({i for h in stream_hits for i in h}), regions,
                    note="multiple_token_stream_matches",
                )

    return {
        "field": field,
        "match_type": "unmatched",
        "evidence_status": "unmatched",
        "matched_region_indices": [],
        "matched_bboxes": [],
        "union_bbox": None,
        "verified": False,
        "note": None,
    }


def _sroie_result(
    field: str,
    match_type: str,
    evidence_status: str,
    indices: list[int],
    regions: list[dict],
    note: str | None = None,
) -> dict:
    bboxes = [regions[i]["bbox"] for i in indices]
    return {
        "field": field,
        "match_type": match_type,
        "evidence_status": evidence_status,
        "matched_region_indices": indices,
        "matched_bboxes": bboxes,
        "union_bbox": union_bbox(bboxes),
        "verified": False,
        "note": note,
    }


def convert_mmdoc_bbox_1000_to_px(
    bbox_1000: list[int], width: int, height: int
) -> dict:
    """Convert MMDocBench [0, 1000]-scaled bbox to original image pixels."""
    if not (
        isinstance(bbox_1000, list)
        and len(bbox_1000) == 4
        and all(isinstance(v, (int, float)) and math.isfinite(v) for v in bbox_1000)
    ):
        return {
            "bbox_1000": bbox_1000,
            "bbox_px": None,
            "bbox_px_float": None,
            "valid_1000": False,
            "valid_px": False,
            "clamped": False,
            "max_rounding_delta_px": None,
            "roundtrip_max_err_1000": None,
            "error": "malformed_bbox",
        }
    x1, y1, x2, y2 = bbox_1000
    valid_1000 = 0 <= x1 < x2 <= 1000 and 0 <= y1 < y2 <= 1000

    fx1 = x1 * width / 1000.0
    fy1 = y1 * height / 1000.0
    fx2 = x2 * width / 1000.0
    fy2 = y2 * height / 1000.0

    rx1, ry1, rx2, ry2 = round(fx1), round(fy1), round(fx2), round(fy2)
    max_round_delta = max(
        abs(rx1 - fx1), abs(ry1 - fy1), abs(rx2 - fx2), abs(ry2 - fy2)
    )

    clamped = False
    cx1 = max(0, min(width, rx1))
    cy1 = max(0, min(height, ry1))
    cx2 = max(0, min(width, rx2))
    cy2 = max(0, min(height, ry2))
    if (cx1, cy1, cx2, cy2) != (rx1, ry1, rx2, ry2):
        clamped = True

    bbox_px = [cx1, cy1, cx2, cy2]
    valid_px = check_box(bbox_px, width, height)

    rt_errs = [
        abs(round(cx1 * 1000.0 / width) - x1) if width else 0,
        abs(round(cy1 * 1000.0 / height) - y1) if height else 0,
        abs(round(cx2 * 1000.0 / width) - x2) if width else 0,
        abs(round(cy2 * 1000.0 / height) - y2) if height else 0,
    ]
    return {
        "bbox_1000": list(bbox_1000),
        "bbox_px": bbox_px,
        "bbox_px_float": [round(fx1, 3), round(fy1, 3), round(fx2, 3), round(fy2, 3)],
        "valid_1000": valid_1000,
        "valid_px": valid_px,
        "clamped": clamped,
        "max_rounding_delta_px": round(max_round_delta, 4),
        "roundtrip_max_err_1000": max(rt_errs),
        "error": None if (valid_1000 and valid_px) else "invalid_bounds_or_zero_area",
    }


def cluster_near_duplicates(
    records: list[dict], threshold: int = 6
) -> tuple[list[dict], dict[str, str]]:
    """Find near-duplicate pairs (dHash Hamming <= threshold) and cluster IDs."""
    n = len(records)
    parent = list(range(n))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            if ra < rb:
                parent[rb] = ra
            else:
                parent[ra] = rb

    pairs = []
    for i in range(n):
        ri = records[i]
        for j in range(i + 1, n):
            rj = records[j]
            if ri["pixel_sha256"] == rj["pixel_sha256"]:
                union(i, j)
                continue
            dh = hamming_hex(ri["dhash"], rj["dhash"])
            ah = hamming_hex(ri["ahash"], rj["ahash"])
            if dh <= threshold:
                union(i, j)
                pairs.append(
                    {
                        "id_a": ri["id"],
                        "id_b": rj["id"],
                        "source_a": ri["source"],
                        "source_b": rj["source"],
                        "dhash_dist": dh,
                        "ahash_dist": ah,
                    }
                )
    groups: dict[int, list[str]] = defaultdict(list)
    for i, r in enumerate(records):
        groups[find(i)].append(r["id"])
    cluster_map: dict[str, str] = {}
    for _, members in groups.items():
        members.sort()
        cid = "ndup-" + sha256(members[0].encode()).hexdigest()[:12]
        for m in members:
            cluster_map[m] = cid
    return pairs, cluster_map


def audit_mmdoc_tsv(tsv_path: Path, staged_by_source_id: dict[str, dict]) -> tuple[list[dict], dict]:
    """Audit all 827 rows of cached MMDocBench TSV without re-downloading."""
    csv.field_size_limit(32 * 1024 * 1024)
    rows_out: list[dict] = []
    pixel_cache: dict[str, dict] = {}
    pixel_counts: Counter = Counter()
    lang_counts: Counter = Counter()
    subtask_counts: Counter = Counter()
    capability_counts: Counter = Counter()
    pii_doc_counts: Counter = Counter()
    unicode_non_nfc = 0
    invalid_1000 = 0
    invalid_px = 0
    clamped_count = 0
    max_round_delta = 0.0
    max_rt_err = 0
    total_answers = 0

    with tsv_path.open(encoding="utf8", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            idx = row["index"]
            raw_img = base64.b64decode(row["image"], validate=True)
            img_sha = sha256(raw_img).hexdigest()
            if img_sha not in pixel_cache:
                pixel_cache[img_sha] = compute_hashes_from_bytes(raw_img)
            img_info = pixel_cache[img_sha]
            pixel_counts[img_info["pixel_sha256"]] += 1

            question = row.get("raw_question") or ""
            answers = parse(row["answer"])
            ans_texts = [str(a.get("answer", "")) for a in answers]
            all_texts = [question] + ans_texts
            lang = detect_language(" ".join(all_texts))
            lang_counts[lang] += 1
            subtask_counts[row.get("sub_task") or "unknown"] += 1
            capability_counts[row.get("capability") or "unknown"] += 1

            uc = check_unicode_issues(all_texts)
            if uc["non_nfc_count"]:
                unicode_non_nfc += 1
            pii_hits = scan_pii(all_texts)
            if pii_hits:
                pii_doc_counts.update(pii_hits.keys())

            converted_answers = []
            for a in answers:
                total_answers += 1
                conv = convert_mmdoc_bbox_1000_to_px(
                    a.get("bbox"), img_info["width"], img_info["height"]
                )
                if not conv["valid_1000"]:
                    invalid_1000 += 1
                if not conv["valid_px"]:
                    invalid_px += 1
                if conv["clamped"]:
                    clamped_count += 1
                if conv["max_rounding_delta_px"] is not None:
                    max_round_delta = max(max_round_delta, conv["max_rounding_delta_px"])
                if conv["roundtrip_max_err_1000"] is not None:
                    max_rt_err = max(max_rt_err, conv["roundtrip_max_err_1000"])
                converted_answers.append(
                    {
                        "answer": a.get("answer"),
                        "bbox_1000": conv["bbox_1000"],
                        "bbox_px": conv["bbox_px"],
                        "bbox_px_float": conv["bbox_px_float"],
                        "valid_1000": conv["valid_1000"],
                        "valid_px": conv["valid_px"],
                        "clamped": conv["clamped"],
                        "max_rounding_delta_px": conv["max_rounding_delta_px"],
                        "roundtrip_max_err_1000": conv["roundtrip_max_err_1000"],
                        "error": conv["error"],
                    }
                )

            staged = staged_by_source_id.get(idx)
            rows_out.append(
                {
                    "index": idx,
                    "staged_review_id": staged["id"] if staged else None,
                    "is_staged_review_row": staged is not None,
                    "image_sha256": img_info["image_sha256"],
                    "pixel_sha256": img_info["pixel_sha256"],
                    "width": img_info["width"],
                    "height": img_info["height"],
                    "sub_task": row.get("sub_task"),
                    "capability": row.get("capability"),
                    "question": question,
                    "answers": converted_answers,
                    "language_detected": lang,
                    "unicode_issues": uc,
                    "pii_flags": pii_hits,
                }
            )

    # Annotate image multiplicity
    for r in rows_out:
        r["questions_on_image"] = pixel_counts[r["pixel_sha256"]]

    multi_q_images = sum(1 for c in pixel_counts.values() if c > 1)
    max_q_per_image = max(pixel_counts.values()) if pixel_counts else 0
    summary = {
        "total_rows": len(rows_out),
        "total_answers": total_answers,
        "unique_images": len(pixel_counts),
        "images_with_multiple_questions": multi_q_images,
        "max_questions_per_image": max_q_per_image,
        "questions_per_image_histogram": {
            str(k): v for k, v in sorted(Counter(pixel_counts.values()).items())
        },
        "invalid_bbox_1000": invalid_1000,
        "invalid_bbox_px": invalid_px,
        "clamped_bbox_count": clamped_count,
        "max_rounding_delta_px": round(max_round_delta, 4),
        "max_roundtrip_err_1000": max_rt_err,
        "language_detected": dict(sorted(lang_counts.items())),
        "sub_tasks": dict(sorted(subtask_counts.items())),
        "capabilities": dict(sorted(capability_counts.items())),
        "non_nfc_rows": unicode_non_nfc,
        "pii_flag_rows_by_type": dict(sorted(pii_doc_counts.items())),
        "rows_with_any_pii_flag": sum(1 for r in rows_out if r["pii_flags"]),
    }
    rows_out.sort(key=lambda r: int(r["index"]) if r["index"].isdigit() else r["index"])
    return rows_out, summary


def build_qualification(
    review_root: Path, cache_root: Path, out_root: Path
) -> dict:
    out_root.mkdir(parents=True, exist_ok=True)
    manifests_dir = out_root / "manifests"
    manifests_dir.mkdir(exist_ok=True)

    # Read original P1 status without modifying review_root.
    p1_status = json.loads((review_root / "status.json").read_text(encoding="utf8"))

    staged_records: list[dict] = []
    per_doc_audit: list[dict] = []
    vietfin_docs: list[dict] = []
    sroie_field_stats: dict[str, Counter] = {
        f: Counter() for f in ("company", "address", "date", "total")
    }
    sroie_by_doc: dict[str, list[dict]] = {}
    mmdoc_staged_by_src_id: dict[str, dict] = {}
    source_revisions: dict[str, str] = {}

    for src in ("vietfin", "sroie", "mmdoc"):
        src_dir = review_root / src
        rows = load_jsonl(src_dir / "review.jsonl")
        for r in rows:
            source_revisions[src] = r["revision"]
            img_path = src_dir / r["image"]
            raw = img_path.read_bytes()
            img_info = compute_hashes_from_bytes(raw)
            integrity_ok = (
                img_info["image_sha256"] == r["image_sha256"]
                and img_info["pixel_sha256"] == r["pixel_sha256"]
            )
            ann = r["annotation"]

            if src == "vietfin":
                texts = [reg["text"] for reg in ann["regions"]]
                bboxes = [reg["bbox"] for reg in ann["regions"]]
                box_stats = analyze_boxes(bboxes, img_info["width"], img_info["height"])
                uc = check_unicode_issues(texts)
                pii_hits = scan_pii(texts)
                lang = detect_language(" ".join(texts))

                numeric_regions = [
                    i for i, t in enumerate(texts) if is_numeric_value(t)
                ]
                num_keys = Counter(
                    normalize_numeric_key(texts[i]) for i in numeric_regions
                )
                repeated_vals = {
                    k: v for k, v in num_keys.items() if v >= 2
                }
                period = parse_vietfin_period(r["source_id"])
                vf_info = {
                    "id": r["id"],
                    "source_id": r["source_id"],
                    "issuer": ann["issuer"],
                    "period": period,
                    "region_count": len(texts),
                    "numeric_region_count": len(numeric_regions),
                    "repeated_numeric_value_types": len(repeated_vals),
                    "repeated_numeric_region_instances": sum(repeated_vals.values()),
                    "has_repeated_numeric": bool(repeated_vals),
                    "box_stats": box_stats,
                    "unicode_issues": uc,
                    "pii_flags": pii_hits,
                    "language_detected": lang,
                }
                vietfin_docs.append(vf_info)
                doc_meta = {
                    "issuer": ann["issuer"],
                    "period": period,
                    "region_count": len(texts),
                    "numeric_region_count": len(numeric_regions),
                    "repeated_numeric_value_types": len(repeated_vals),
                    "box_stats": box_stats,
                    "unicode_issues": uc,
                    "pii_flags": pii_hits,
                    "language_detected": lang,
                    "annotation_complete": len(texts) > 0 and box_stats["invalid_boxes"] == 0,
                }
            elif src == "sroie":
                texts = [reg["text"] for reg in ann["regions"]]
                ent_texts = [str(v) for v in ann["entities"].values()]
                bboxes = [reg["bbox"] for reg in ann["regions"]]
                box_stats = analyze_boxes(bboxes, img_info["width"], img_info["height"])
                uc = check_unicode_issues(texts + ent_texts)
                pii_hits = scan_pii(texts + ent_texts)
                lang = detect_language(" ".join(texts))

                matches = []
                for field in ("company", "address", "date", "total"):
                    m = match_sroie_entity(field, ann["entities"][field], ann["regions"])
                    matches.append(m)
                    sroie_field_stats[field][m["match_type"]] += 1
                sroie_by_doc[r["id"]] = matches
                doc_meta = {
                    "region_count": len(texts),
                    "entity_count": len(ann["entities"]),
                    "evidence_match_types": {
                        m["field"]: m["match_type"] for m in matches
                    },
                    "box_stats": box_stats,
                    "unicode_issues": uc,
                    "pii_flags": pii_hits,
                    "language_detected": lang,
                    "annotation_complete": all(
                        bool(ann["entities"].get(f))
                        for f in ("company", "address", "date", "total")
                    )
                    and box_stats["invalid_boxes"] == 0,
                }
            else:
                mmdoc_staged_by_src_id[r["source_id"]] = r
                texts = [ann["question"]] + [
                    str(a.get("answer", "")) for a in ann["answers"]
                ]
                convs = [
                    convert_mmdoc_bbox_1000_to_px(
                        a.get("bbox"), img_info["width"], img_info["height"]
                    )
                    for a in ann["answers"]
                ]
                px_boxes = [c["bbox_px"] for c in convs if c["bbox_px"] is not None]
                box_stats = analyze_boxes(px_boxes, img_info["width"], img_info["height"])
                box_stats["invalid_1000"] = sum(1 for c in convs if not c["valid_1000"])
                uc = check_unicode_issues(texts)
                pii_hits = scan_pii(texts)
                lang = detect_language(" ".join(texts))
                doc_meta = {
                    "answer_count": len(ann["answers"]),
                    "bbox_conversions": convs,
                    "box_stats": box_stats,
                    "unicode_issues": uc,
                    "pii_flags": pii_hits,
                    "language_detected": lang,
                    "annotation_complete": bool(ann["question"])
                    and bool(ann["answers"])
                    and all(c["valid_1000"] and c["valid_px"] for c in convs),
                }

            rec = {
                "id": r["id"],
                "source": src,
                "revision": r["revision"],
                "source_id": r["source_id"],
                "image": r["image"],
                "integrity_ok": integrity_ok,
                "usage_restriction": USAGE_RESTRICTIONS[src],
                "pii_status": "potential_pii_flagged" if doc_meta["pii_flags"] else "unknown",
                "language_status": "unverified",
                "review_status": "pending",
                **img_info,
                **doc_meta,
            }
            staged_records.append(rec)
            per_doc_audit.append(rec)

    # Exact duplicate & near-duplicate detection across all 300 staged images
    pixel_groups: dict[str, list[str]] = defaultdict(list)
    for rec in staged_records:
        pixel_groups[rec["pixel_sha256"]].append(rec["id"])
    exact_dup_groups = {k: sorted(v) for k, v in pixel_groups.items() if len(v) > 1}
    near_dup_pairs, ndup_cluster_map = cluster_near_duplicates(staged_records, threshold=6)

    # Attach cluster_id and template_id to every staged record
    for rec in per_doc_audit:
        if rec["source"] == "vietfin":
            rec["cluster_id"] = f"vietfin-issuer-{rec['issuer']}"
            rec["template_id"] = f"vietfin-{rec['issuer']}-{rec['period']}"
        elif rec["source"] == "sroie":
            rec["cluster_id"] = f"sroie-{ndup_cluster_map[rec['id']]}"
            rec["template_id"] = f"sroie-receipt-{ndup_cluster_map[rec['id']]}"
        else:
            rec["cluster_id"] = f"mmdoc-{ndup_cluster_map[rec['id']]}"
            rec["template_id"] = f"mmdoc-doc-{ndup_cluster_map[rec['id']]}"

    # Audit all 827 MMDocBench TSV records
    mmdoc_all_rows, mmdoc_tsv_summary = audit_mmdoc_tsv(
        cache_root / "vqa.tsv", mmdoc_staged_by_src_id
    )

    # Build standardized candidate manifests (all remain unverified / pending review)
    ocr_candidates: list[dict] = []
    kie_candidates: list[dict] = []
    vqa_candidates: list[dict] = []
    gvqa_candidates: list[dict] = []

    rec_by_id = {r["id"]: r for r in per_doc_audit}
    for src in ("vietfin", "sroie"):
        for r in load_jsonl(review_root / src / "review.jsonl"):
            audit = rec_by_id[r["id"]]
            base = {
                "id": f"{src}-ocr-{r['id'][:16]}",
                "source": src,
                "revision": r["revision"],
                "source_id": r["source_id"],
                "doc_id": r["id"],
                "cluster_id": audit["cluster_id"],
                "template_id": audit["template_id"],
                "image": f"{src}/{r['image']}",
                "language": audit["language_detected"],
                "language_status": "unverified",
                "pii_status": audit["pii_status"],
                "pii_flags": audit["pii_flags"],
                "usage_restriction": audit["usage_restriction"],
                "review_status": "pending",
                "ready_for_inference": False,
            }
            exclusions = ["human_review_pending", "pii_unverified", "license_review_pending"]
            if not audit["integrity_ok"]:
                exclusions.append("image_integrity_failed")
            if audit["box_stats"]["invalid_boxes"] > 0:
                exclusions.append("invalid_bbox")
            if audit["pii_flags"]:
                exclusions.append("potential_pii_detected")
            eligible_ocr = (
                audit["integrity_ok"]
                and audit["box_stats"]["invalid_boxes"] == 0
                and audit["region_count"] > 0
            )
            ocr_candidates.append(
                {
                    **base,
                    "task": "ocr",
                    "annotation_status": "region_ocr_available",
                    "evidence": {
                        "type": "ocr_regions",
                        "region_count": audit["region_count"],
                        "invalid_boxes": audit["box_stats"]["invalid_boxes"],
                    },
                    "eligible": eligible_ocr,
                    "exclusion_reasons": exclusions if eligible_ocr else exclusions + ["ocr_incomplete"],
                }
            )

            # KIE candidate record (strictly honest about schema/evidence gaps)
            if src == "vietfin":
                kie_candidates.append(
                    {
                        **base,
                        "id": f"{src}-kie-{r['id'][:16]}",
                        "task": "kie",
                        "annotation_status": "missing_semantic_labels",
                        "evidence": {"type": "ocr_regions_only", "region_count": audit["region_count"]},
                        "eligible": False,
                        "exclusion_reasons": exclusions + ["missing_kie_semantic_schema"],
                    }
                )
            else:
                matches = sroie_by_doc[r["id"]]
                all_matched = all(
                    m["match_type"] not in ("unmatched", "ambiguous") for m in matches
                )
                kie_exclusions = list(exclusions)
                kie_exclusions.append("header_only_schema_not_supported_by_sku_scorer")
                if not all_matched:
                    kie_exclusions.append("unmatched_or_ambiguous_evidence")
                kie_candidates.append(
                    {
                        **base,
                        "id": f"{src}-kie-{r['id'][:16]}",
                        "task": "kie",
                        "annotation_status": (
                            "evidence_matched_unverified"
                            if all_matched
                            else "evidence_incomplete_or_ambiguous"
                        ),
                        "evidence": {
                            "type": "entity_to_ocr_match",
                            "fields": matches,
                        },
                        "eligible": False,
                        "exclusion_reasons": kie_exclusions,
                    }
                )

    # MMDocBench VQA & Grounded VQA candidate manifests (all 827 TSV records!)
    for row in mmdoc_all_rows:
        uid = sha256(f"mmdoc-vqa/{row['index']}".encode()).hexdigest()[:16]
        staged_id = row["staged_review_id"]
        doc_id = staged_id if staged_id else f"mmdoc-img-{row['pixel_sha256'][:16]}"
        cluster_id = (
            rec_by_id[staged_id]["cluster_id"]
            if staged_id and staged_id in rec_by_id
            else f"mmdoc-img-{row['pixel_sha256'][:12]}"
        )
        all_valid_1000 = all(a["valid_1000"] for a in row["answers"])
        all_valid_px = all(a["valid_px"] for a in row["answers"])
        has_single_box = len(row["answers"]) == 1 and all_valid_px

        exclusions = ["human_review_pending", "pii_unverified", "license_review_pending"]
        if not row["is_staged_review_row"]:
            exclusions.append("not_in_100_staged_review_subset")
        if row["pii_flags"]:
            exclusions.append("potential_pii_detected")
        if not all_valid_1000:
            exclusions.append("invalid_bbox_1000")
        if not all_valid_px:
            exclusions.append("invalid_bbox_px")

        base = {
            "id": f"mmdoc-vqa-{uid}",
            "source": "mmdoc",
            "revision": source_revisions.get("mmdoc", "unknown"),
            "source_id": row["index"],
            "doc_id": doc_id,
            "cluster_id": cluster_id,
            "template_id": f"mmdoc-{row['sub_task'] or 'unknown'}",
            "image": (
                f"mmdoc/{rec_by_id[staged_id]['image']}"
                if staged_id and staged_id in rec_by_id
                else None
            ),
            "language": row["language_detected"],
            "language_status": "unverified",
            "pii_status": "potential_pii_flagged" if row["pii_flags"] else "unknown",
            "pii_flags": row["pii_flags"],
            "usage_restriction": USAGE_RESTRICTIONS["mmdoc"],
            "review_status": "pending",
            "ready_for_inference": False,
            "is_staged_review_row": row["is_staged_review_row"],
            "questions_on_image": row["questions_on_image"],
        }
        vqa_candidates.append(
            {
                **base,
                "task": "vqa",
                "annotation_status": "qa_available_unverified",
                "evidence": {
                    "type": "bbox_1000_and_px",
                    "answers": row["answers"],
                },
                "eligible": bool(row["question"]) and bool(row["answers"]),
                "exclusion_reasons": exclusions,
            }
        )
        gvqa_candidates.append(
            {
                **base,
                "id": f"mmdoc-gvqa-{uid}",
                "task": "grounded_vqa",
                "annotation_status": (
                    "single_box_px_converted_unverified"
                    if has_single_box
                    else "invalid_or_multi_box"
                ),
                "evidence": {
                    "type": "bbox_1000_and_px",
                    "bbox_1000": row["answers"][0]["bbox_1000"] if row["answers"] else None,
                    "bbox_px": row["answers"][0]["bbox_px"] if row["answers"] else None,
                    "valid_1000": all_valid_1000,
                    "valid_px": all_valid_px,
                    "clamped": any(a["clamped"] for a in row["answers"]),
                },
                "eligible": has_single_box,
                "exclusion_reasons": exclusions if has_single_box else exclusions + ["not_single_valid_box"],
            }
        )

    # Sort all outputs deterministically
    per_doc_audit.sort(key=lambda r: (r["source"], r["id"]))
    vietfin_docs.sort(key=lambda r: (r["issuer"], r["source_id"]))
    ocr_candidates.sort(key=lambda r: r["id"])
    kie_candidates.sort(key=lambda r: r["id"])
    vqa_candidates.sort(key=lambda r: r["id"])
    gvqa_candidates.sort(key=lambda r: r["id"])

    # Aggregate statistics (sanitized — safe to reference in public docs)
    per_source_stats: dict[str, dict] = {}
    for src in ("vietfin", "sroie", "mmdoc"):
        srecs = [r for r in per_doc_audit if r["source"] == src]
        widths = [r["width"] for r in srecs]
        heights = [r["height"] for r in srecs]
        per_source_stats[src] = {
            "count": len(srecs),
            "integrity_ok": sum(1 for r in srecs if r["integrity_ok"]),
            "annotation_complete": sum(1 for r in srecs if r["annotation_complete"]),
            "formats": dict(sorted(Counter(r["format"] for r in srecs).items())),
            "modes": dict(sorted(Counter(r["mode"] for r in srecs).items())),
            "width_min_median_max": [min(widths), int(np.median(widths)), max(widths)],
            "height_min_median_max": [min(heights), int(np.median(heights)), max(heights)],
            "language_detected": dict(
                sorted(Counter(r["language_detected"] for r in srecs).items())
            ),
            "non_nfc_docs": sum(1 for r in srecs if r["unicode_issues"]["non_nfc_count"] > 0),
            "control_char_docs": sum(1 for r in srecs if r["unicode_issues"]["control_char_count"] > 0),
            "zero_width_docs": sum(1 for r in srecs if r["unicode_issues"]["zero_width_count"] > 0),
            "total_boxes": sum(r["box_stats"]["total_boxes"] for r in srecs),
            "invalid_boxes": sum(r["box_stats"]["invalid_boxes"] for r in srecs),
            "overlap_pairs_iou_gt_05": sum(
                r["box_stats"]["overlap_pairs_iou_gt_05"] for r in srecs
            ),
            "docs_with_any_pii_flag": sum(1 for r in srecs if r["pii_flags"]),
            "pii_flag_docs_by_type": dict(
                sorted(
                    Counter(k for r in srecs for k in r["pii_flags"].keys()).items()
                )
            ),
            "distinct_clusters": len({r["cluster_id"] for r in srecs}),
            "distinct_templates": len({r["template_id"] for r in srecs}),
            "usage_restriction": USAGE_RESTRICTIONS[src],
        }

    # VietFinTab summary
    vf_issuers: dict[str, int] = dict(
        sorted(Counter(d["issuer"] for d in vietfin_docs).items())
    )
    vf_periods: dict[str, int] = dict(
        sorted(Counter(d["period"] for d in vietfin_docs).items())
    )
    vietfin_summary = {
        "docs": len(vietfin_docs),
        "issuers": len(vf_issuers),
        "docs_per_issuer": vf_issuers,
        "docs_per_period": vf_periods,
        "total_regions": sum(d["region_count"] for d in vietfin_docs),
        "total_numeric_regions": sum(d["numeric_region_count"] for d in vietfin_docs),
        "docs_with_repeated_numeric": sum(1 for d in vietfin_docs if d["has_repeated_numeric"]),
        "total_repeated_numeric_value_types": sum(
            d["repeated_numeric_value_types"] for d in vietfin_docs
        ),
        "total_repeated_numeric_region_instances": sum(
            d["repeated_numeric_region_instances"] for d in vietfin_docs
        ),
        "eligible_ocr": sum(
            1 for c in ocr_candidates if c["source"] == "vietfin" and c["eligible"]
        ),
        "eligible_kie": 0,
        "eligible_vqa": 0,
        "note": "No semantic KIE labels or VQA pairs fabricated from OCR regions.",
    }

    # SROIE evidence summary
    sroie_summary = {
        "docs": len(sroie_by_doc),
        "fields": {
            field: dict(sorted(sroie_field_stats[field].items()))
            for field in ("company", "address", "date", "total")
        },
        "all_four_fields_matched_non_ambiguous": sum(
            1
            for matches in sroie_by_doc.values()
            if all(m["match_type"] not in ("unmatched", "ambiguous") for m in matches)
        ),
        "any_field_unmatched": sum(
            1
            for matches in sroie_by_doc.values()
            if any(m["match_type"] == "unmatched" for m in matches)
        ),
        "any_field_ambiguous": sum(
            1
            for matches in sroie_by_doc.values()
            if any(m["match_type"] == "ambiguous" for m in matches)
        ),
        "verified_ground_truth": 0,
        "note": "Fuzzy/normalized/multi matches remain unverified candidates.",
    }

    near_dup_summary = {
        "dhash_hamming_threshold": 6,
        "exact_duplicate_groups_across_300": len(exact_dup_groups),
        "near_duplicate_pairs_total": len(near_dup_pairs),
        "near_duplicate_pairs_by_source_pair": dict(
            sorted(
                Counter(
                    f"{min(p['source_a'], p['source_b'])}-{max(p['source_a'], p['source_b'])}"
                    for p in near_dup_pairs
                ).items()
            )
        ),
    }

    manifest_summary = {
        "ocr": {
            "total": len(ocr_candidates),
            "eligible": sum(1 for c in ocr_candidates if c["eligible"]),
            "by_source": dict(
                sorted(Counter(c["source"] for c in ocr_candidates if c["eligible"]).items())
            ),
            "ready_for_inference": sum(1 for c in ocr_candidates if c["ready_for_inference"]),
        },
        "kie": {
            "total": len(kie_candidates),
            "eligible": sum(1 for c in kie_candidates if c["eligible"]),
            "by_source": dict(
                sorted(Counter(c["source"] for c in kie_candidates if c["eligible"]).items())
            ),
            "ready_for_inference": sum(1 for c in kie_candidates if c["ready_for_inference"]),
        },
        "vqa": {
            "total": len(vqa_candidates),
            "eligible": sum(1 for c in vqa_candidates if c["eligible"]),
            "eligible_in_staged_100": sum(
                1 for c in vqa_candidates if c["eligible"] and c["is_staged_review_row"]
            ),
            "by_source": dict(
                sorted(Counter(c["source"] for c in vqa_candidates if c["eligible"]).items())
            ),
            "ready_for_inference": sum(1 for c in vqa_candidates if c["ready_for_inference"]),
        },
        "grounded_vqa": {
            "total": len(gvqa_candidates),
            "eligible": sum(1 for c in gvqa_candidates if c["eligible"]),
            "eligible_in_staged_100": sum(
                1 for c in gvqa_candidates if c["eligible"] and c["is_staged_review_row"]
            ),
            "by_source": dict(
                sorted(Counter(c["source"] for c in gvqa_candidates if c["eligible"]).items())
            ),
            "ready_for_inference": sum(1 for c in gvqa_candidates if c["ready_for_inference"]),
        },
    }

    audit_summary = {
        "phase": "P1.2",
        "state": "QUALIFIED_REVIEW_REQUIRED",
        "approved_for_inference": 0,
        "p1_state": p1_status["state"],
        "staged_documents_audited": len(per_doc_audit),
        "per_source": per_source_stats,
        "duplicates": near_dup_summary,
        "vietfin": vietfin_summary,
        "sroie_evidence": sroie_summary,
        "mmdoc_full_tsv": mmdoc_tsv_summary,
        "manifests": manifest_summary,
    }

    # Write all artifacts
    write(out_root / "per_doc_audit.jsonl", per_doc_audit)
    write(out_root / "mmdoc_all_827.jsonl", mmdoc_all_rows)
    write(manifests_dir / "ocr_candidates.jsonl", ocr_candidates)
    write(manifests_dir / "kie_candidates.jsonl", kie_candidates)
    write(manifests_dir / "vqa_candidates.jsonl", vqa_candidates)
    write(manifests_dir / "grounded_vqa_candidates.jsonl", gvqa_candidates)
    write_json(out_root / "near_duplicate_pairs.json", near_dup_pairs)
    write_json(out_root / "vietfin_analysis.json", {"summary": vietfin_summary, "docs": vietfin_docs})
    write_json(out_root / "sroie_evidence_summary.json", sroie_summary)
    write_json(out_root / "mmdoc_full_audit.json", mmdoc_tsv_summary)
    write_json(out_root / "audit_summary.json", audit_summary)

    # Record deterministic SHA-256 inventory of all outputs
    inventory = {
        str(p.relative_to(out_root)): file_sha256(p)
        for p in sorted(out_root.rglob("*"))
        if p.is_file() and p.name != "status.json"
    }
    status = {
        "phase": "P1.2",
        "state": "QUALIFIED_REVIEW_REQUIRED",
        "approved_for_inference": 0,
        "outputs_sha256": inventory,
    }
    write_json(out_root / "status.json", status)
    return audit_summary


def main() -> None:
    os.umask(0o077)
    parser = argparse.ArgumentParser(description="P1.2 dataset qualification pipeline")
    parser.add_argument("--review-root", type=Path, default=REVIEW_ROOT)
    parser.add_argument("--cache-root", type=Path, default=CACHE_ROOT)
    parser.add_argument("--out-root", type=Path, default=OUT_ROOT)
    parser.add_argument(
        "--check-deterministic",
        action="store_true",
        help="Rebuild in a temp dir and verify byte-identical outputs.",
    )
    args = parser.parse_args()

    if not args.review_root.is_dir():
        raise SystemExit(f"Missing review root: {args.review_root}")
    if not (args.cache_root / "vqa.tsv").is_file():
        raise SystemExit(f"Missing cached TSV: {args.cache_root / 'vqa.tsv'}")

    with tempfile.TemporaryDirectory(dir=args.out_root.parent) as tmp:
        stage = Path(tmp) / "qualified"
        summary = build_qualification(args.review_root, args.cache_root, stage)
        if args.out_root.exists():
            def inv(d: Path) -> dict[str, str]:
                return {
                    str(p.relative_to(d)): file_sha256(p)
                    for p in sorted(d.rglob("*"))
                    if p.is_file()
                }

            if args.check_deterministic and inv(stage) != inv(args.out_root):
                raise ValueError("non-deterministic output detected")
            # Replace atomically via temp backup
            backup = Path(tmp) / "old"
            args.out_root.rename(backup)
            stage.rename(args.out_root)
        else:
            stage.rename(args.out_root)

    print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
