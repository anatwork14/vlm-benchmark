"""P1.3 dataset repair, canonical identity, header-only KIE manifests, and private HTML reviewer.

Reads private/p1/review-v1/, private/p1/qualified-v1/, and private/p1/cache/
read-only. Never modifies original artifacts or downloads data.
Writes deterministic versioned outputs to private/p1/p1-3-v1/.
"""

from __future__ import annotations

import argparse
import base64
import csv
import hashlib
import html
import io
import json
import os
import re
import shutil
import tempfile
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path

from PIL import Image
from rapidfuzz.distance import Levenshtein

from docfaith.demo import write
from docfaith.metrics import nfc, parse
from scripts.qualify import (
    CACHE_ROOT,
    REVIEW_ROOT,
    USAGE_RESTRICTIONS,
    compute_hashes_from_bytes,
    convert_mmdoc_bbox_1000_to_px,
    detect_language,
    file_sha256,
    hamming_hex,
    load_jsonl,
    match_sroie_entity,
    normalize_alnum,
    normalize_text,
    parse_currency_decimal,
    scan_pii,
    write_json,
)

QUALIFIED_ROOT = Path("private/p1/qualified-v1")
OUT_ROOT = Path("private/p1/p1-3-v1")

FMT_EXT = {"PNG": ".png", "JPEG": ".jpg", "TIFF": ".tif", "WEBP": ".webp"}

ABBREV_MAP = {
    "jln": "jalan",
    "tmn": "taman",
    "kl": "kuala lumpur",
    "s/b": "sdn bhd",
    "sb": "sdn bhd",
    "bldg": "building",
    "flr": "floor",
    "blk": "block",
    "no": "no",
    "st": "street",
    "rd": "road",
    "ave": "avenue",
    "sel": "selangor",
    "jhr": "johor",
    "png": "penang",
}


def canonical_image_id(pixel_sha256: str) -> str:
    return f"img-{pixel_sha256[:16]}"


def expand_abbreviations(text: str) -> str:
    s = normalize_text(text)
    s = s.replace("s/b", "sdn bhd")
    tokens = re.sub(r"[^a-z0-9\s]", " ", s).split()
    out = []
    for t in tokens:
        expanded = ABBREV_MAP.get(t, t)
        out.extend(expanded.split())
    return " ".join(out)


def diagnose_sroie_address(address: str, regions: list[dict]) -> dict:
    """Detailed diagnosis of why SROIE address evidence matches or fails."""
    raw_ocr = " ".join(r["text"] for r in regions)
    norm_addr = normalize_text(address)
    norm_ocr = normalize_text(raw_ocr)
    alnum_addr = normalize_alnum(address)
    alnum_ocr = normalize_alnum(raw_ocr)
    abbr_addr = expand_abbreviations(address)
    abbr_ocr = expand_abbreviations(raw_ocr)

    exact_in_ocr = address in raw_ocr
    norm_in_ocr = bool(norm_addr and norm_addr in norm_ocr)
    alnum_in_ocr = bool(alnum_addr and alnum_addr in alnum_ocr)
    abbr_in_ocr = bool(abbr_addr and abbr_addr in abbr_ocr)

    addr_toks = set(alnum_addr.split())
    ocr_toks = set(alnum_ocr.split())
    inter = addr_toks & ocr_toks
    recall = len(inter) / len(addr_toks) if addr_toks else 0.0
    precision_local = len(inter) / len(ocr_toks) if ocr_toks else 0.0

    # Best sliding window edit distance on normalized OCR token stream
    ocr_stream = alnum_ocr.split()
    a_words = alnum_addr.split()
    best_ed = len(alnum_addr)
    best_win_tok_f1 = 0.0
    if a_words and ocr_stream:
        win_len = len(a_words)
        # Scan windows of length win_len to keep runtime fast and exact.
        for start in range(max(1, len(ocr_stream) - win_len + 1)):
            win = ocr_stream[start : start + win_len]
            win_str = " ".join(win)
            ed = Levenshtein.distance(alnum_addr, win_str)
            if ed < best_ed:
                best_ed = ed
            wset = set(win)
            ov = len(addr_toks & wset)
            if ov:
                p = ov / len(wset)
                r = ov / len(addr_toks)
                f1 = 2 * p * r / (p + r)
                if f1 > best_win_tok_f1:
                    best_win_tok_f1 = f1
    norm_ed = best_ed / max(len(alnum_addr), 1)

    if exact_in_ocr:
        bucket = "exact_present_in_joined_ocr"
    elif norm_in_ocr or alnum_in_ocr:
        bucket = "normalized_present_in_joined_ocr"
    elif abbr_in_ocr:
        bucket = "abbreviation_variant"
    elif recall >= 0.8:
        bucket = "minor_ocr_or_order_difference"
    elif recall >= 0.4:
        bucket = "partial_ocr_missing_content"
    else:
        bucket = "severe_ocr_missing_or_mismatch"

    return {
        "exact_in_ocr": exact_in_ocr,
        "norm_in_ocr": norm_in_ocr,
        "alnum_in_ocr": alnum_in_ocr,
        "abbreviation_match": abbr_in_ocr,
        "token_recall_in_doc": round(recall, 4),
        "token_precision_in_doc": round(precision_local, 4),
        "best_window_token_f1": round(best_win_tok_f1, 4),
        "best_window_char_edit_distance": best_ed,
        "best_window_norm_edit_distance": round(norm_ed, 4),
        "missing_token_count": len(addr_toks - ocr_toks),
        "entity_token_count": len(addr_toks),
        "bucket": bucket,
    }


def classify_near_dup_pair(
    rec_a: dict, rec_b: dict, tokens_a: set[str], tokens_b: set[str], dhash_dist: int
) -> dict:
    """Distinguish confirmed duplicates from template similarity and dHash false positives."""
    ahash_dist = hamming_hex(rec_a["ahash"], rec_b["ahash"])
    ar_a = rec_a["width"] / max(rec_a["height"], 1)
    ar_b = rec_b["width"] / max(rec_b["height"], 1)
    ar_diff = abs(ar_a - ar_b) / max(ar_a, ar_b)
    union = tokens_a | tokens_b
    ocr_jacc = len(tokens_a & tokens_b) / len(union) if union else 0.0
    same_source = rec_a["source"] == rec_b["source"]
    same_issuer = (
        rec_a.get("issuer_id") is not None
        and rec_a.get("issuer_id") == rec_b.get("issuer_id")
    )

    if ahash_dist <= 4 and ar_diff <= 0.10 and ocr_jacc >= 0.70:
        classification = "confirmed_near_duplicate"
        merge_for_split = True
    elif not same_source:
        classification = "dhash_false_positive_cross_source"
        merge_for_split = False
    elif rec_a["source"] == "vietfin" and same_issuer:
        classification = "same_issuer_template_similar"
        merge_for_split = True
    elif rec_a["source"] == "vietfin" and not same_issuer:
        classification = "similar_template_different_issuer"
        merge_for_split = False
    elif rec_a["source"] == "sroie":
        if ahash_dist <= 6 and ocr_jacc >= 0.40:
            classification = "sroie_same_merchant_or_template"
            merge_for_split = True
        else:
            classification = "sroie_similar_receipt_layout"
            merge_for_split = False
    else:
        classification = "unresolved_visual_similarity"
        merge_for_split = False

    return {
        "canonical_image_id_a": rec_a["canonical_image_id"],
        "canonical_image_id_b": rec_b["canonical_image_id"],
        "source_a": rec_a["source"],
        "source_b": rec_b["source"],
        "issuer_a": rec_a.get("issuer_id"),
        "issuer_b": rec_b.get("issuer_id"),
        "dhash_dist": dhash_dist,
        "ahash_dist": ahash_dist,
        "aspect_ratio_diff": round(ar_diff, 4),
        "ocr_token_jaccard": round(ocr_jacc, 4),
        "classification": classification,
        "merge_for_split": merge_for_split,
    }


def _union_find(items: list[str], edges: list[tuple[str, str]], prefix: str) -> dict[str, str]:
    parent = {x: x for x in items}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for a, b in edges:
        ra, rb = find(a), find(b)
        if ra != rb:
            if ra < rb:
                parent[rb] = ra
            else:
                parent[ra] = rb

    groups: dict[str, list[str]] = defaultdict(list)
    for x in items:
        groups[find(x)].append(x)
    out: dict[str, str] = {}
    for _, members in groups.items():
        members.sort()
        gid = f"{prefix}-{sha256(members[0].encode()).hexdigest()[:12]}"
        for m in members:
            out[m] = gid
    return out


def build_review_html(out_root: Path, review_items: list[dict], summary: dict) -> None:
    """Write a local, self-contained HTML review interface under private/."""
    ui_dir = out_root / "review_ui"
    ui_dir.mkdir(parents=True, exist_ok=True)
    # Use relative path from review_ui/index.html to materialized/original images.
    data_json = json.dumps(review_items, ensure_ascii=False).replace("</", "<\\/")
    summary_json = json.dumps(summary, ensure_ascii=False).replace("</", "<\\/")

    html_doc = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>ViEn-DocFaith P1.3 Private Local Review</title>
<style>
  body {{ font-family: system-ui, -apple-system, sans-serif; margin: 16px; background: #f6f7f9; color: #1b2430; }}
  header {{ display: flex; flex-wrap: wrap; gap: 12px; align-items: center; margin-bottom: 12px; }}
  .controls {{ display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 12px; }}
  select, input, button, textarea {{ padding: 6px 10px; border: 1px solid #cbd2d9; border-radius: 6px; font-size: 13px; }}
  button.primary {{ background: #1d4ed8; color: white; border-color: #1d4ed8; cursor: pointer; }}
  .layout {{ display: grid; grid-template-columns: 1.3fr 1fr; gap: 16px; }}
  .card {{ background: white; border: 1px solid #d9e2ec; border-radius: 8px; padding: 12px; }}
  .img-wrap {{ position: relative; max-height: 75vh; overflow: auto; border: 1px solid #e4e7eb; background: #fafafa; }}
  .img-wrap img {{ display: block; max-width: 100%; height: auto; }}
  svg.overlay {{ position: absolute; top: 0; left: 0; pointer-events: none; }}
  .badge {{ display: inline-block; padding: 2px 7px; border-radius: 999px; font-size: 11px; background: #e2e8f0; margin-right: 4px; }}
  .badge.warn {{ background: #fef3c7; color: #92400e; }}
  .badge.bad {{ background: #fee2e2; color: #991b1b; }}
  pre {{ background: #f8fafc; padding: 8px; border-radius: 6px; overflow: auto; max-height: 220px; font-size: 12px; white-space: pre-wrap; }}
</style>
</head>
<body>
<header>
  <h2 style="margin:0;">ViEn-DocFaith P1.3 — Private Local Review</h2>
  <span class="badge warn">PRIVATE — DO NOT COMMIT OR SHARE</span>
  <span class="badge" id="progressBadge"></span>
</header>
<div class="controls">
  <select id="srcFilter">
    <option value="all">All sources</option>
    <option value="vietfin">VietFinTab</option>
    <option value="sroie">SROIE</option>
    <option value="mmdoc">MMDocBench</option>
  </select>
  <select id="flagFilter">
    <option value="all">All items</option>
    <option value="pii">PII flagged only</option>
    <option value="ambig">Ambiguous/unmatched only</option>
    <option value="pending">Undecided only</option>
  </select>
  <button id="prevBtn">&larr; Prev</button>
  <span id="counter"></span>
  <button id="nextBtn">Next &rarr;</button>
  <label><input type="checkbox" id="showBoxes" checked> Show boxes</label>
  <button class="primary" id="exportBtn">Export Decisions JSON</button>
</div>
<div class="layout">
  <div class="card">
    <div id="metaBadges" style="margin-bottom:8px;"></div>
    <div class="img-wrap">
      <img id="docImg" alt="document preview">
      <svg id="boxSvg" class="overlay"></svg>
    </div>
  </div>
  <div class="card">
    <h3 id="itemTitle" style="margin-top:0;"></h3>
    <div id="itemMeta" style="font-size:12px;color:#475569;margin-bottom:8px;"></div>
    <h4 style="margin:8px 0 4px;">Ground Truth / Annotation</h4>
    <pre id="gtBox"></pre>
    <h4 style="margin:8px 0 4px;">Flags &amp; Evidence Diagnostics</h4>
    <pre id="diagBox"></pre>
    <h4 style="margin:8px 0 4px;">Reviewer Decision (saved locally in browser; export to file)</h4>
    <div style="display:flex;gap:8px;margin-bottom:6px;flex-wrap:wrap;">
      <select id="decisionSelect">
        <option value="">-- unreviewed --</option>
        <option value="approve">approve</option>
        <option value="reject">reject</option>
        <option value="redact_required">redact_required</option>
        <option value="needs_edit">needs_edit</option>
      </select>
      <select id="langSelect">
        <option value="">lang: unverified</option>
        <option value="vi">vi</option>
        <option value="en">en</option>
        <option value="mixed">mixed</option>
      </select>
      <select id="piiSelect">
        <option value="">pii: pending_review</option>
        <option value="no_pii_verified">no_pii_verified</option>
        <option value="pii_present">pii_present</option>
        <option value="redacted_verified">redacted_verified</option>
      </select>
    </div>
    <textarea id="noteInput" rows="3" style="width:100%;" placeholder="Review notes..."></textarea>
    <div style="margin-top:6px;">
      <button id="saveDecisionBtn" class="primary">Save Decision</button>
    </div>
  </div>
</div>
<script>
const ITEMS = {data_json};
const SUMMARY = {summary_json};
const STORE_KEY = 'docfaith_p1_3_review_decisions_v1';
let decisions = JSON.parse(localStorage.getItem(STORE_KEY) || '{{}}');
let filtered = ITEMS.slice();
let idx = 0;

function applyFilters() {{
  const src = document.getElementById('srcFilter').value;
  const fl = document.getElementById('flagFilter').value;
  filtered = ITEMS.filter(x => {{
    if (src !== 'all' && x.source !== src) return false;
    if (fl === 'pii' && !Object.keys(x.pii_flags || {{}}).length) return false;
    if (fl === 'ambig' && !x.has_evidence_issue) return false;
    if (fl === 'pending' && (decisions[x.id] && decisions[x.id].decision)) return false;
    return true;
  }});
  idx = 0;
  render();
}}

function drawBoxes(item) {{
  const img = document.getElementById('docImg');
  const svg = document.getElementById('boxSvg');
  svg.innerHTML = '';
  if (!document.getElementById('showBoxes').checked || !item.boxes || !item.boxes.length) return;
  const w = img.clientWidth || item.width;
  const h = img.clientHeight || item.height;
  svg.setAttribute('width', w);
  svg.setAttribute('height', h);
  svg.setAttribute('viewBox', `0 0 ${{item.width}} ${{item.height}}`);
  for (const b of item.boxes) {{
    const r = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
    r.setAttribute('x', b.bbox[0]);
    r.setAttribute('y', b.bbox[1]);
    r.setAttribute('width', Math.max(1, b.bbox[2] - b.bbox[0]));
    r.setAttribute('height', Math.max(1, b.bbox[3] - b.bbox[1]));
    r.setAttribute('fill', 'none');
    r.setAttribute('stroke', b.color || '#e11d48');
    r.setAttribute('stroke-width', '2');
    svg.appendChild(r);
  }}
}}

function render() {{
  const decided = Object.values(decisions).filter(d => d && d.decision).length;
  document.getElementById('progressBadge').textContent = `Reviewed: ${{decided}} / ${{ITEMS.length}}`;
  document.getElementById('counter').textContent = filtered.length ? `${{idx+1}} / ${{filtered.length}}` : '0 / 0';
  if (!filtered.length) {{
    document.getElementById('itemTitle').textContent = 'No items match filter';
    return;
  }}
  const item = filtered[idx];
  document.getElementById('itemTitle').textContent = `${{item.source}} · ${{item.id}}`;
  document.getElementById('itemMeta').textContent =
    `canonical_image_id=${{item.canonical_image_id}} | split_group=${{item.split_group_id}} | lang=${{item.language_detected}} (unverified) | ${{item.width}}x${{item.height}}`;
  const badges = [];
  if (Object.keys(item.pii_flags || {{}}).length) badges.push('<span class="badge bad">PII FLAG</span>');
  if (item.has_evidence_issue) badges.push('<span class="badge warn">EVIDENCE ISSUE</span>');
  badges.push(`<span class="badge">review: ${{(decisions[item.id]||{{}}).decision || 'pending'}}</span>`);
  document.getElementById('metaBadges').innerHTML = badges.join('');
  document.getElementById('gtBox').textContent = JSON.stringify(item.annotation_preview, null, 2);
  document.getElementById('diagBox').textContent = JSON.stringify({{
    pii_flags: item.pii_flags,
    evidence: item.evidence_diag,
    template_id: item.template_id,
    duplicate_group_id: item.duplicate_group_id,
  }}, null, 2);
  const d = decisions[item.id] || {{}};
  document.getElementById('decisionSelect').value = d.decision || '';
  document.getElementById('langSelect').value = d.language || '';
  document.getElementById('piiSelect').value = d.pii_status || '';
  document.getElementById('noteInput').value = d.note || '';
  const img = document.getElementById('docImg');
  img.onload = () => drawBoxes(item);
  img.src = item.image_rel_path;
  if (img.complete) drawBoxes(item);
}}

document.getElementById('srcFilter').onchange = applyFilters;
document.getElementById('flagFilter').onchange = applyFilters;
document.getElementById('showBoxes').onchange = () => filtered[idx] && drawBoxes(filtered[idx]);
document.getElementById('prevBtn').onclick = () => {{ if (idx > 0) {{ idx--; render(); }} }};
document.getElementById('nextBtn').onclick = () => {{ if (idx < filtered.length - 1) {{ idx++; render(); }} }};
document.getElementById('saveDecisionBtn').onclick = () => {{
  const item = filtered[idx];
  if (!item) return;
  decisions[item.id] = {{
    id: item.id,
    canonical_image_id: item.canonical_image_id,
    decision: document.getElementById('decisionSelect').value,
    language: document.getElementById('langSelect').value,
    pii_status: document.getElementById('piiSelect').value,
    note: document.getElementById('noteInput').value,
  }};
  localStorage.setItem(STORE_KEY, JSON.stringify(decisions));
  render();
}};
document.getElementById('exportBtn').onclick = () => {{
  const blob = new Blob([JSON.stringify({{summary: SUMMARY, decisions}}, null, 2)], {{type: 'application/json'}});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'p1_3_review_decisions.json';
  a.click();
}};
applyFilters();
</script>
</body>
</html>
"""
    (ui_dir / "index.html").write_text(html_doc, encoding="utf8")


def build_p1_3(
    review_root: Path,
    cache_root: Path,
    qualified_root: Path,
    out_root: Path,
) -> dict:
    out_root.mkdir(parents=True, exist_ok=True)
    mmdoc_img_dir = out_root / "mmdoc_images"
    mmdoc_img_dir.mkdir(parents=True, exist_ok=True)
    datasets_dir = out_root / "datasets"
    datasets_dir.mkdir(parents=True, exist_ok=True)

    # Load existing 300 staged records (read-only)
    staged_by_src: dict[str, list[dict]] = {}
    img_meta_by_id: dict[str, dict] = {}
    ocr_tokens_by_cid: dict[str, set[str]] = {}
    staged_mmdoc_by_pixel: dict[str, dict] = {}
    staged_records_for_ndup: list[dict] = []

    for src in ("vietfin", "sroie", "mmdoc"):
        rows = load_jsonl(review_root / src / "review.jsonl")
        staged_by_src[src] = rows
        for r in rows:
            img_path = review_root / src / r["image"]
            raw = img_path.read_bytes()
            h = compute_hashes_from_bytes(raw)
            cid = canonical_image_id(h["pixel_sha256"])
            issuer = r["annotation"]["issuer"] if src == "vietfin" else None
            rec = {
                "id": r["id"],
                "source": src,
                "revision": r["revision"],
                "source_id": r["source_id"],
                "canonical_image_id": cid,
                "issuer_id": issuer,
                "image_path": img_path,
                **h,
            }
            img_meta_by_id[r["id"]] = rec
            staged_records_for_ndup.append(rec)
            if src == "mmdoc":
                staged_mmdoc_by_pixel[h["pixel_sha256"]] = rec
            if src in ("vietfin", "sroie"):
                txt = " ".join(reg["text"] for reg in r["annotation"]["regions"])
            else:
                txt = r["annotation"]["question"] + " " + " ".join(
                    str(a.get("answer", "")) for a in r["annotation"]["answers"]
                )
            ocr_tokens_by_cid[cid] = set(normalize_alnum(txt).split())

    # TASK 2 — Classify all dHash <= 6 candidate pairs rigorously
    classified_pairs: list[dict] = []
    confirmed_dup_edges: list[tuple[str, str]] = []
    split_edges: list[tuple[str, str]] = []
    n = len(staged_records_for_ndup)
    for i in range(n):
        ra = staged_records_for_ndup[i]
        for j in range(i + 1, n):
            rb = staged_records_for_ndup[j]
            dh = hamming_hex(ra["dhash"], rb["dhash"])
            if dh <= 6:
                cp = classify_near_dup_pair(
                    ra,
                    rb,
                    ocr_tokens_by_cid[ra["canonical_image_id"]],
                    ocr_tokens_by_cid[rb["canonical_image_id"]],
                    dh,
                )
                classified_pairs.append(cp)
                if cp["classification"] == "confirmed_near_duplicate":
                    confirmed_dup_edges.append(
                        (ra["canonical_image_id"], rb["canonical_image_id"])
                    )
                if cp["merge_for_split"]:
                    split_edges.append(
                        (ra["canonical_image_id"], rb["canonical_image_id"])
                    )

    # Also keep all VietFinTab documents from the same issuer in one split group
    vf_by_issuer: dict[str, list[str]] = defaultdict(list)
    for rec in staged_records_for_ndup:
        if rec["source"] == "vietfin":
            vf_by_issuer[rec["issuer_id"]].append(rec["canonical_image_id"])
    for _, cids in vf_by_issuer.items():
        cids.sort()
        for k in range(1, len(cids)):
            split_edges.append((cids[0], cids[k]))

    all_staged_cids = sorted({r["canonical_image_id"] for r in staged_records_for_ndup})
    dup_group_map = _union_find(all_staged_cids, confirmed_dup_edges, "dup")
    split_group_map = _union_find(all_staged_cids, split_edges, "split")

    # TASK 1 — Materialize ALL 298 unique MMDocBench images from review-v1 + cached TSV
    csv.field_size_limit(32 * 1024 * 1024)
    mmdoc_images: dict[str, dict] = {}
    mmdoc_qa_rows: list[dict] = []
    mmdoc_rev = staged_by_src["mmdoc"][0]["revision"]
    staged_pixel_set = set(staged_mmdoc_by_pixel.keys())

    with (cache_root / "vqa.tsv").open(encoding="utf8", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            idx = row["index"]
            raw_img = base64.b64decode(row["image"], validate=True)
            img_info = compute_hashes_from_bytes(raw_img)
            px = img_info["pixel_sha256"]
            cid = canonical_image_id(px)
            is_staged_img = px in staged_pixel_set

            if cid not in mmdoc_images:
                ext = FMT_EXT[img_info["format"]]
                fname = f"{cid}{ext}"
                dst_path = mmdoc_img_dir / fname
                if is_staged_img:
                    shutil.copy2(staged_mmdoc_by_pixel[px]["image_path"], dst_path)
                else:
                    dst_path.write_bytes(raw_img)
                # Ensure MMDocBench images also have deterministic group IDs
                sg = split_group_map.get(cid, f"split-mmdoc-{px[:12]}")
                dg = dup_group_map.get(cid, f"dup-{px[:12]}")
                mmdoc_images[cid] = {
                    "canonical_image_id": cid,
                    "pixel_sha256": px,
                    "image_sha256": img_info["image_sha256"],
                    "width": img_info["width"],
                    "height": img_info["height"],
                    "format": img_info["format"],
                    "filename": fname,
                    "is_staged_100_image": is_staged_img,
                    "split_group_id": sg,
                    "duplicate_group_id": dg,
                }

            question = row.get("raw_question") or ""
            answers = parse(row["answer"])
            conv_answers = [
                {
                    "answer": a.get("answer"),
                    **convert_mmdoc_bbox_1000_to_px(
                        a.get("bbox"), img_info["width"], img_info["height"]
                    ),
                }
                for a in answers
            ]
            all_texts = [question] + [str(a.get("answer", "")) for a in answers]
            lang = detect_language(" ".join(all_texts))
            pii = scan_pii(all_texts)

            qid = f"mmdoc-q-{idx}"
            mmdoc_qa_rows.append(
                {
                    "id": qid,
                    "question_id": qid,
                    "source": "mmdoc",
                    "revision": mmdoc_rev,
                    "source_document_id": idx,
                    "canonical_image_id": cid,
                    "issuer_id": None,
                    "template_id": f"mmdoc-{row.get('sub_task') or 'unknown'}",
                    "duplicate_group_id": mmdoc_images[cid]["duplicate_group_id"],
                    "split_group_id": mmdoc_images[cid]["split_group_id"],
                    "image": f"../../mmdoc_images/{mmdoc_images[cid]['filename']}",
                    "is_staged_100_image": is_staged_img,
                    "sub_task": row.get("sub_task"),
                    "capability": row.get("capability"),
                    "prompt": question,
                    "gt": str(conv_answers[0]["answer"]) if conv_answers else "",
                    "answers": conv_answers,
                    "language": lang,
                    "language_status": "unverified",
                    "pii_flags": pii,
                    "usage_restriction": USAGE_RESTRICTIONS["mmdoc"],
                }
            )

    mmdoc_qa_rows.sort(key=lambda r: r["source_document_id"])

    # TASK 4 — Full SROIE address diagnosis & BIND candidate discovery
    sroie_addr_buckets: Counter = Counter()
    sroie_field_counts: dict[str, Counter] = {
        f: Counter() for f in ("company", "address", "date", "total")
    }
    sroie_addr_diags: list[dict] = []
    sroie_bind_candidates: list[dict] = []
    sroie_records: list[dict] = []

    for r in staged_by_src["sroie"]:
        meta = img_meta_by_id[r["id"]]
        cid = meta["canonical_image_id"]
        ann = r["annotation"]
        regions = ann["regions"]
        ents = ann["entities"]
        matches = {}
        for field in ("company", "address", "date", "total"):
            m = match_sroie_entity(field, ents[field], regions)
            matches[field] = m
            sroie_field_counts[field][m["match_type"]] += 1

        addr_diag = diagnose_sroie_address(ents["address"], regions)
        sroie_addr_buckets[addr_diag["bucket"]] += 1
        sroie_addr_diags.append({"id": r["id"], "canonical_image_id": cid, **addr_diag})

        # Repeated total-value regions for future BIND experiments
        target_total_dec = parse_currency_decimal(ents["total"])
        total_hit_indices = [
            i
            for i, reg in enumerate(regions)
            if target_total_dec is not None
            and parse_currency_decimal(reg["text"]) == target_total_dec
        ]
        if len(total_hit_indices) >= 2:
            sroie_bind_candidates.append(
                {
                    "id": r["id"],
                    "canonical_image_id": cid,
                    "split_group_id": split_group_map[cid],
                    "repeated_total_region_count": len(total_hit_indices),
                    "region_indices": total_hit_indices,
                    "status": "bind_candidate_unverified",
                }
            )

        texts = [reg["text"] for reg in regions] + [str(v) for v in ents.values()]
        pii = scan_pii(texts)
        lang = detect_language(" ".join(reg["text"] for reg in regions))
        all_non_ambig = all(
            matches[f]["match_type"] not in ("unmatched", "ambiguous")
            for f in ("company", "address", "date", "total")
        )
        sroie_records.append(
            {
                "raw": r,
                "meta": meta,
                "matches": matches,
                "addr_diag": addr_diag,
                "pii": pii,
                "lang": lang,
                "all_non_ambig": all_non_ambig,
            }
        )

    # Helper to copy/reference images cleanly inside each dataset dir
    def write_task_dataset(
        name: str, manifests: list[dict], requests: list[dict]
    ) -> dict:
        d = datasets_dir / name
        d.mkdir(parents=True, exist_ok=True)
        write(d / "manifest_candidates.jsonl", manifests)
        write(d / "requests.jsonl", requests)
        return {
            "total": len(manifests),
            "task_eligible": sum(1 for m in manifests if m["task_eligibility"] == "eligible"),
            "annotation_verified": sum(1 for m in manifests if m["annotation_verification"] == "verified"),
            "privacy_cleared": sum(1 for m in manifests if m["privacy_clearance"] == "cleared"),
            "inference_authorized": sum(1 for m in manifests if m["inference_authorization"] == "authorized"),
        }

    def status_block(eligible: bool, pii: dict, extra_excl: list[str] | None = None) -> dict:
        reasons = ["human_review_pending", "license_review_pending"]
        if pii:
            reasons.append("potential_pii_flagged")
        if extra_excl:
            reasons.extend(extra_excl)
        return {
            "task_eligibility": "eligible" if eligible else "ineligible",
            "annotation_verification": "unverified",
            "privacy_clearance": "flagged_potential_pii" if pii else "pending_review",
            "inference_authorization": "not_authorized",
            "exclusion_reasons": reasons,
        }

    # 1. VietFinTab OCR (region_transcription; NO fabricated reading order)
    vf_ocr_m, vf_ocr_r = [], []
    review_items: list[dict] = []
    for r in sorted(staged_by_src["vietfin"], key=lambda x: x["id"]):
        meta = img_meta_by_id[r["id"]]
        cid = meta["canonical_image_id"]
        regs = r["annotation"]["regions"]
        texts = [x["text"] for x in regs]
        pii = scan_pii(texts)
        lang = detect_language(" ".join(texts))
        stem = r["source_id"].split("/")[-1]
        parts = stem.split("_")
        period = f"{parts[1]}_{parts[2]}" if len(parts) >= 3 else "unknown"
        tid = f"vietfin-{meta['issuer_id']}-{period}"
        img_rel = f"../../../review-v1/vietfin/{r['image']}"
        uid = f"vietfin-ocr-{r['id'][:16]}"
        st = status_block(bool(regs), pii)
        vf_ocr_m.append(
            {
                "id": uid,
                "source": "vietfin",
                "revision": r["revision"],
                "source_document_id": r["source_id"],
                "canonical_image_id": cid,
                "issuer_id": meta["issuer_id"],
                "template_id": tid,
                "duplicate_group_id": dup_group_map[cid],
                "split_group_id": split_group_map[cid],
                "image": img_rel,
                "task": "ocr",
                "ocr_granularity": "region_transcription",
                "language": lang,
                "language_status": "unverified",
                "region_count": len(regs),
                "pii_flags": pii,
                "usage_restriction": USAGE_RESTRICTIONS["vietfin"],
                **st,
            }
        )
        vf_ocr_r.append(
            {
                "id": uid,
                "image": img_rel,
                "prompt": "Transcribe every annotated text region in this document image.",
                "task": "ocr",
                "language": lang,
            }
        )
        review_items.append(
            {
                "id": uid,
                "source": "vietfin",
                "canonical_image_id": cid,
                "split_group_id": split_group_map[cid],
                "duplicate_group_id": dup_group_map[cid],
                "template_id": tid,
                "width": meta["width"],
                "height": meta["height"],
                "image_rel_path": f"../../review-v1/vietfin/{r['image']}",
                "language_detected": lang,
                "pii_flags": pii,
                "has_evidence_issue": False,
                "boxes": [{"bbox": x["bbox"], "color": "#2563eb"} for x in regs[:120]],
                "annotation_preview": {"issuer": meta["issuer_id"], "region_count": len(regs)},
                "evidence_diag": {"ocr_granularity": "region_transcription"},
            }
        )

    # 2, 3, 4. SROIE OCR, Standard KIE (header_only), Grounded KIE
    sr_ocr_m, sr_ocr_r = [], []
    sr_kie_m, sr_kie_r = [], []
    sr_gkie_m, sr_gkie_r = [], []
    for sr in sorted(sroie_records, key=lambda x: x["raw"]["id"]):
        r = sr["raw"]
        meta = sr["meta"]
        cid = meta["canonical_image_id"]
        regs = r["annotation"]["regions"]
        ents = r["annotation"]["entities"]
        matches = sr["matches"]
        pii = sr["pii"]
        lang = sr["lang"]
        img_rel = f"../../../review-v1/sroie/{r['image']}"
        tid = f"sroie-receipt-{dup_group_map[cid]}"
        common = {
            "source": "sroie",
            "revision": r["revision"],
            "source_document_id": r["source_id"],
            "canonical_image_id": cid,
            "issuer_id": None,
            "template_id": tid,
            "duplicate_group_id": dup_group_map[cid],
            "split_group_id": split_group_map[cid],
            "image": img_rel,
            "language": lang,
            "language_status": "unverified",
            "pii_flags": pii,
            "usage_restriction": USAGE_RESTRICTIONS["sroie"],
        }
        # SROIE OCR
        oid = f"sroie-ocr-{r['id'][:16]}"
        sr_ocr_m.append(
            {
                "id": oid,
                **common,
                "task": "ocr",
                "ocr_granularity": "region_transcription",
                "region_count": len(regs),
                **status_block(bool(regs), pii),
            }
        )
        sr_ocr_r.append(
            {
                "id": oid,
                "image": img_rel,
                "prompt": "Transcribe every annotated text region in this receipt image.",
                "task": "ocr",
                "language": lang,
            }
        )
        # SROIE Standard KIE (header_only) — missing bbox does NOT exclude!
        kid = f"sroie-kie-{r['id'][:16]}"
        gold_header = {
            "header": {k: ents[k] for k in ("company", "address", "date", "total")}
        }
        sr_kie_m.append(
            {
                "id": kid,
                **common,
                "task": "kie",
                "kie_profile": "header_only",
                "gt": gold_header,
                "bind_candidate": matches["total"]["match_type"] == "ambiguous",
                **status_block(True, pii),
            }
        )
        sr_kie_r.append(
            {
                "id": kid,
                "image": img_rel,
                "prompt": 'Extract company, address, date, and total as strict JSON: {"header":{"company":...,"address":...,"date":...,"total":...}}',
                "task": "kie",
                "language": lang,
            }
        )
        # SROIE Grounded KIE — strictly requires all 4 non-ambiguous matched boxes
        gkid = f"sroie-gkie-{r['id'][:16]}"
        g_excl = [] if sr["all_non_ambig"] else ["incomplete_or_ambiguous_evidence_boxes"]
        sr_gkie_m.append(
            {
                "id": gkid,
                **common,
                "task": "kie",
                "kie_profile": "header_only",
                "gt": gold_header,
                "evidence": matches,
                **status_block(sr["all_non_ambig"], pii, g_excl),
            }
        )
        sr_gkie_r.append(
            {
                "id": gkid,
                "image": img_rel,
                "prompt": 'Extract company, address, date, and total with bounding boxes as strict JSON.',
                "task": "kie",
                "language": lang,
            }
        )
        ev_boxes = []
        for f, m in matches.items():
            for b in m["matched_bboxes"]:
                ev_boxes.append({"bbox": b, "color": "#d97706" if m["match_type"] == "ambiguous" else "#16a34a"})
        review_items.append(
            {
                "id": kid,
                "source": "sroie",
                "canonical_image_id": cid,
                "split_group_id": split_group_map[cid],
                "duplicate_group_id": dup_group_map[cid],
                "template_id": tid,
                "width": meta["width"],
                "height": meta["height"],
                "image_rel_path": f"../../review-v1/sroie/{r['image']}",
                "language_detected": lang,
                "pii_flags": pii,
                "has_evidence_issue": not sr["all_non_ambig"],
                "boxes": ev_boxes,
                "annotation_preview": gold_header,
                "evidence_diag": {
                    "match_types": {f: matches[f]["match_type"] for f in ("company", "address", "date", "total")},
                    "address_diagnosis": sr["addr_diag"]["bucket"],
                },
            }
        )

    # 5, 6. MMDocBench VQA & Grounded VQA (ALL 827 records, canonical image IDs)
    mm_vqa_m, mm_vqa_r = [], []
    mm_gvqa_m, mm_gvqa_r = [], []
    for row in mmdoc_qa_rows:
        cid = row["canonical_image_id"]
        img_meta = mmdoc_images[cid]
        has_single_px = (
            len(row["answers"]) == 1
            and row["answers"][0]["valid_1000"]
            and row["answers"][0]["valid_px"]
        )
        st_vqa = status_block(bool(row["prompt"]) and bool(row["answers"]), row["pii_flags"])
        st_gvqa = status_block(
            has_single_px,
            row["pii_flags"],
            [] if has_single_px else ["invalid_or_multi_box"],
        )
        base_mm = {
            "source": "mmdoc",
            "revision": row["revision"],
            "source_document_id": row["source_document_id"],
            "canonical_image_id": cid,
            "question_id": row["question_id"],
            "issuer_id": None,
            "template_id": row["template_id"],
            "duplicate_group_id": row["duplicate_group_id"],
            "split_group_id": row["split_group_id"],
            "image": row["image"],
            "is_staged_100_image": row["is_staged_100_image"],
            "sub_task": row["sub_task"],
            "language": row["language"],
            "language_status": "unverified",
            "pii_flags": row["pii_flags"],
            "usage_restriction": row["usage_restriction"],
        }
        mm_vqa_m.append(
            {
                "id": f"mmdoc-vqa-{row['source_document_id']}",
                **base_mm,
                "task": "vqa",
                "gt": row["gt"],
                **st_vqa,
            }
        )
        mm_vqa_r.append(
            {
                "id": f"mmdoc-vqa-{row['source_document_id']}",
                "image": row["image"],
                "prompt": row["prompt"],
                "task": "vqa",
                "language": row["language"],
            }
        )
        mm_gvqa_m.append(
            {
                "id": f"mmdoc-gvqa-{row['source_document_id']}",
                **base_mm,
                "task": "vqa",
                "grounded": True,
                "gt": row["gt"],
                "bbox_1000": row["answers"][0]["bbox_1000"] if row["answers"] else None,
                "bbox": row["answers"][0]["bbox_px"] if has_single_px else None,
                **st_gvqa,
            }
        )
        mm_gvqa_r.append(
            {
                "id": f"mmdoc-gvqa-{row['source_document_id']}",
                "image": row["image"],
                "prompt": row["prompt"] + " Also return the evidence bounding box in pixel coordinates.",
                "task": "vqa",
                "language": row["language"],
            }
        )
        if row["is_staged_100_image"] and row["id"] == mmdoc_qa_rows[0]["id"] or (
            row["is_staged_100_image"] and len([x for x in review_items if x["source"] == "mmdoc" and x["canonical_image_id"] == cid]) == 0
        ):
            review_items.append(
                {
                    "id": row["id"],
                    "source": "mmdoc",
                    "canonical_image_id": cid,
                    "split_group_id": row["split_group_id"],
                    "duplicate_group_id": row["duplicate_group_id"],
                    "template_id": row["template_id"],
                    "width": img_meta["width"],
                    "height": img_meta["height"],
                    "image_rel_path": f"../mmdoc_images/{img_meta['filename']}",
                    "language_detected": row["language"],
                    "pii_flags": row["pii_flags"],
                    "has_evidence_issue": not has_single_px,
                    "boxes": [
                        {"bbox": a["bbox_px"], "color": "#dc2626"}
                        for a in row["answers"]
                        if a["bbox_px"]
                    ],
                    "annotation_preview": {"question": row["prompt"], "answer": row["gt"]},
                    "evidence_diag": {
                        "bbox_1000": row["answers"][0]["bbox_1000"] if row["answers"] else None,
                        "bbox_px": row["answers"][0]["bbox_px"] if row["answers"] else None,
                    },
                }
            )

    ds_stats = {
        "vietfin_ocr": write_task_dataset("vietfin_ocr", vf_ocr_m, vf_ocr_r),
        "sroie_ocr": write_task_dataset("sroie_ocr", sr_ocr_m, sr_ocr_r),
        "sroie_kie_standard": write_task_dataset("sroie_kie_standard", sr_kie_m, sr_kie_r),
        "sroie_kie_grounded": write_task_dataset("sroie_kie_grounded", sr_gkie_m, sr_gkie_r),
        "mmdoc_vqa": write_task_dataset("mmdoc_vqa", mm_vqa_m, mm_vqa_r),
        "mmdoc_gvqa": write_task_dataset("mmdoc_gvqa", mm_gvqa_m, mm_gvqa_r),
    }

    # Verify zero cluster fragmentation & zero broken local image references
    cid_to_splits: dict[str, set[str]] = defaultdict(set)
    for row in mmdoc_qa_rows:
        cid_to_splits[row["canonical_image_id"]].add(row["split_group_id"])
    fragmented_cids = sum(1 for s in cid_to_splits.values() if len(s) > 1)
    broken_mmdoc_refs = sum(
        1 for row in mmdoc_qa_rows if not (datasets_dir / "mmdoc_vqa" / row["image"]).resolve().is_file()
    )

    pair_class_counts = dict(sorted(Counter(p["classification"] for p in classified_pairs).items()))
    summary = {
        "phase": "P1.3",
        "state": "P1_3_REPAIRED_REVIEW_REQUIRED",
        "approved_for_inference": 0,
        "mmdoc": {
            "canonical_images": len(mmdoc_images),
            "materialized_from_staged_100": sum(1 for v in mmdoc_images.values() if v["is_staged_100_image"]),
            "materialized_from_tsv_cache": sum(1 for v in mmdoc_images.values() if not v["is_staged_100_image"]),
            "qa_records": len(mmdoc_qa_rows),
            "qa_records_on_staged_100_images": sum(1 for r in mmdoc_qa_rows if r["is_staged_100_image"]),
            "distinct_split_groups": len({r["split_group_id"] for r in mmdoc_qa_rows}),
            "fragmented_canonical_images": fragmented_cids,
            "broken_local_image_refs": broken_mmdoc_refs,
        },
        "near_duplicates": {
            "candidate_dhash_pairs": len(classified_pairs),
            "classifications": pair_class_counts,
            "confirmed_near_duplicate_edges": len(confirmed_dup_edges),
            "distinct_split_groups_across_300_staged": len(set(split_group_map.values())),
        },
        "sroie_evidence_diagnosis": {
            "fields": {f: dict(sorted(sroie_field_counts[f].items())) for f in ("company", "address", "date", "total")},
            "address_buckets": dict(sorted(sroie_addr_buckets.items())),
            "repeated_total_bind_candidates": len(sroie_bind_candidates),
            "standard_kie_eligible": ds_stats["sroie_kie_standard"]["task_eligible"],
            "grounded_kie_eligible": ds_stats["sroie_kie_grounded"]["task_eligible"],
        },
        "datasets": ds_stats,
        "review_ui_items": len(review_items),
    }

    review_items.sort(key=lambda x: (x["source"], x["id"]))
    write_json(out_root / "near_duplicate_audit.json", classified_pairs)
    write_json(out_root / "sroie_address_diagnosis.json", sroie_addr_diags)
    write_json(out_root / "sroie_bind_candidates.json", sroie_bind_candidates)
    write(out_root / "mmdoc_canonical_827.jsonl", mmdoc_qa_rows)
    write_json(out_root / "summary.json", summary)
    build_review_html(out_root, review_items, summary)

    inventory = {
        str(p.relative_to(out_root)): file_sha256(p)
        for p in sorted(out_root.rglob("*"))
        if p.is_file() and p.name != "status.json"
    }
    write_json(
        out_root / "status.json",
        {
            "phase": "P1.3",
            "state": "P1_3_REPAIRED_REVIEW_REQUIRED",
            "approved_for_inference": 0,
            "outputs_sha256": inventory,
        },
    )
    return summary


def main() -> None:
    os.umask(0o077)
    parser = argparse.ArgumentParser(description="P1.3 dataset repair and finalization")
    parser.add_argument("--review-root", type=Path, default=REVIEW_ROOT)
    parser.add_argument("--cache-root", type=Path, default=CACHE_ROOT)
    parser.add_argument("--qualified-root", type=Path, default=QUALIFIED_ROOT)
    parser.add_argument("--out-root", type=Path, default=OUT_ROOT)
    parser.add_argument("--check-deterministic", action="store_true")
    args = parser.parse_args()

    with tempfile.TemporaryDirectory(dir=args.out_root.parent) as tmp:
        stage = Path(tmp) / "p1_3"
        summary = build_p1_3(args.review_root, args.cache_root, args.qualified_root, stage)
        if args.out_root.exists():
            def inv(d: Path) -> dict[str, str]:
                return {
                    str(p.relative_to(d)): file_sha256(p)
                    for p in sorted(d.rglob("*"))
                    if p.is_file()
                }
            if args.check_deterministic and inv(stage) != inv(args.out_root):
                raise ValueError("non-deterministic P1.3 output detected")
            backup = Path(tmp) / "old"
            args.out_root.rename(backup)
            stage.rename(args.out_root)
        else:
            stage.rename(args.out_root)

    print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
