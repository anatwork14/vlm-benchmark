"""P1.4 final end-to-end benchmark integration pipeline.

Builds structurally evaluator-compatible datasets with contained image roots,
extracts deterministic region-level OCR crops (10,252 regions across VietFinTab
and SROIE), performs the global 498-image near-duplicate audit, and generates
an expanded private HTML review interface covering all 498 images, 827 QA rows,
10,252 OCR regions, SROIE entities, and suspected duplicate pairs.

Never fabricates privacy clearance, annotation verification, or inference
authorization. Writes outputs to private/p1/p1-4-v1/ (git-ignored).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import tempfile
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path

from PIL import Image

from docfaith.demo import write
from docfaith.evaluate import check_box, validate
from docfaith.metrics import nfc
from scripts.finalize_p1_3 import canonical_image_id, _union_find
from scripts.qualify import (
    compute_hashes_from_bytes,
    detect_language,
    file_sha256,
    hamming_hex,
    load_jsonl,
    match_sroie_entity,
    normalize_alnum,
    scan_pii,
    write_json,
)

REVIEW_ROOT = Path("private/p1/review-v1")
P13_ROOT = Path("private/p1/p1-3-v1")
OUT_ROOT = Path("private/p1/p1-4-v1")
DECISIONS_DIR = Path("private/p1/review_decisions")

REGION_OCR_PROMPT_VI = "Đọc chính xác văn bản trong ảnh cắt vùng tài liệu này. Chỉ trả về văn bản gốc."
REGION_OCR_PROMPT_EN = "Transcribe the exact text shown in this cropped document region. Return only the text."
KIE_STD_PROMPT_EN = (
    'Extract company, address, date, and total from this receipt as strict JSON: '
    '{"header":{"company":...,"address":...,"date":...,"total":...}}'
)
KIE_GRD_PROMPT_EN = (
    'Extract company, address, date, and total from this diagnostic receipt as strict JSON: '
    '{"header":{"company":...,"address":...,"date":...,"total":...}}'
)


def link_or_copy(src: Path, dst: Path) -> None:
    """Hardlink inside dataset root (keeps resolve() contained & saves disk)."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        return
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


def classify_pair_498(
    ra: dict, rec_b: dict, tokens_a: set[str] | None, tokens_b: set[str] | None, dh: int
) -> dict:
    """Classify a dHash <= 6 pair over all 498 canonical images.

    Cross-source comparisons do NOT treat QA text as equivalent to OCR transcripts.
    """
    ah = hamming_hex(ra["ahash"], rec_b["ahash"])
    ar_a = ra["width"] / max(ra["height"], 1)
    ar_b = rec_b["width"] / max(rec_b["height"], 1)
    ar_diff = abs(ar_a - ar_b) / max(ar_a, ar_b)
    same_source = ra["source"] == rec_b["source"]
    same_issuer = (
        ra.get("issuer_id") is not None and ra.get("issuer_id") == rec_b.get("issuer_id")
    )

    if same_source and tokens_a is not None and tokens_b is not None:
        union = tokens_a | tokens_b
        text_jacc = round(len(tokens_a & tokens_b) / len(union), 4) if union else 0.0
        text_mode = "same_source_ocr" if ra["source"] != "mmdoc" else "same_source_qa"
    else:
        text_jacc = None
        text_mode = "not_comparable_qa_vs_ocr"

    if not same_source:
        if ah >= 16:
            classification = "cross_source_dhash_false_positive"
            merge_for_split = False
        else:
            classification = "cross_source_unresolved_visual_similarity"
            merge_for_split = False
    elif ra["source"] == "mmdoc":
        if ah <= 4 and ar_diff <= 0.10 and (text_jacc is not None and text_jacc >= 0.70):
            classification = "mmdoc_confirmed_near_duplicate"
            merge_for_split = True
        elif ah <= 8 and ar_diff <= 0.10:
            classification = "mmdoc_similar_page_or_table_unresolved"
            merge_for_split = True
        else:
            classification = "mmdoc_similar_layout_unresolved"
            merge_for_split = False
    elif ra["source"] == "vietfin":
        if ah <= 4 and ar_diff <= 0.10 and (text_jacc is not None and text_jacc >= 0.70):
            classification = "confirmed_near_duplicate"
            merge_for_split = True
        elif same_issuer:
            classification = "same_issuer_template_similar"
            merge_for_split = True
        else:
            classification = "similar_template_different_issuer_unresolved"
            merge_for_split = False
    else:
        if ah <= 4 and ar_diff <= 0.10 and (text_jacc is not None and text_jacc >= 0.70):
            classification = "confirmed_near_duplicate"
            merge_for_split = True
        elif ah <= 6 and (text_jacc is not None and text_jacc >= 0.40):
            classification = "sroie_same_merchant_or_template"
            merge_for_split = True
        else:
            classification = "sroie_similar_receipt_layout_unresolved"
            merge_for_split = False

    return {
        "canonical_image_id_a": ra["canonical_image_id"],
        "canonical_image_id_b": rec_b["canonical_image_id"],
        "source_a": ra["source"],
        "source_b": rec_b["source"],
        "issuer_a": ra.get("issuer_id"),
        "issuer_b": rec_b.get("issuer_id"),
        "dhash_dist": dh,
        "ahash_dist": ah,
        "aspect_ratio_diff": round(ar_diff, 4),
        "text_comparison_mode": text_mode,
        "text_token_jaccard": text_jacc,
        "classification": classification,
        "merge_for_split": merge_for_split,
    }


def write_review_ui(out_root: Path, review_payload: dict, decisions_dir: Path) -> None:
    """Write expanded private local HTML reviewer (no truncation, paginated)."""
    ui_dir = out_root / "review_ui"
    data_dir = ui_dir / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    decisions_dir.mkdir(parents=True, exist_ok=True)

    # Write separate JSON data files so large region lists load cleanly
    for key in ("images", "regions", "qa", "sroie_entities", "duplicates"):
        write_json(data_dir / f"{key}.json", review_payload[key])
    write_json(data_dir / "summary.json", review_payload["summary"])

    # Note: decisions are persisted outside p1-4-v1/ via export/import file path.
    html_doc = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>ViEn-DocFaith P1.4 — Private Full Review Console</title>
<style>
  body { font-family: system-ui, -apple-system, sans-serif; margin: 16px; background: #f4f6f8; color: #1f2933; }
  h1 { font-size: 18px; margin: 0 0 8px; }
  .tabs { display: flex; gap: 6px; margin-bottom: 12px; flex-wrap: wrap; }
  .tab { padding: 7px 12px; border: 1px solid #cbd2d9; background: #fff; border-radius: 6px; cursor: pointer; font-size: 13px; }
  .tab.active { background: #1d4ed8; color: #fff; border-color: #1d4ed8; }
  .bar { display: flex; gap: 8px; align-items: center; margin-bottom: 10px; flex-wrap: wrap; }
  select, input, button, textarea { padding: 5px 8px; border: 1px solid #cbd2d9; border-radius: 5px; font-size: 12px; }
  button.primary { background: #1d4ed8; color: #fff; border-color: #1d4ed8; cursor: pointer; }
  table { width: 100%; border-collapse: collapse; background: #fff; font-size: 12px; }
  th, td { border: 1px solid #e4e7eb; padding: 6px; text-align: left; vertical-align: top; }
  th { background: #f8fafc; position: sticky; top: 0; }
  .badge { display: inline-block; padding: 2px 6px; border-radius: 999px; font-size: 11px; background: #e2e8f0; }
  .warn { background: #fef3c7; color: #92400e; }
  .bad { background: #fee2e2; color: #991b1b; }
  img.thumb { max-width: 240px; max-height: 180px; border: 1px solid #cbd2d9; }
</style>
</head>
<body>
<h1>ViEn-DocFaith P1.4 — Private Full Review Console <span class="badge bad">PRIVATE — DO NOT COMMIT</span></h1>
<div class="bar">
  <span id="statusText" class="badge">Loading data...</span>
  <button class="primary" id="exportBtn">Export Decisions (save to private/p1/review_decisions/p1_4_decisions.json)</button>
  <label>Import Decisions: <input type="file" id="importInput" accept=".json"></label>
</div>
<div class="tabs">
  <button class="tab active" data-tab="images">Canonical Images (498)</button>
  <button class="tab" data-tab="regions">OCR Regions (10,252)</button>
  <button class="tab" data-tab="qa">MMDocBench QA (827)</button>
  <button class="tab" data-tab="sroie_entities">SROIE Entities (400)</button>
  <button class="tab" data-tab="duplicates">Suspected Duplicates (132)</button>
</div>
<div class="bar">
  <input type="text" id="searchInput" placeholder="Filter by ID / source / text...">
  <select id="pageSizeSel">
    <option value="25">25 / page</option>
    <option value="50" selected>50 / page</option>
    <option value="100">100 / page</option>
  </select>
  <button id="prevPage">&larr; Prev</button>
  <span id="pageInfo"></span>
  <button id="nextPage">Next &rarr;</button>
</div>
<div id="content"></div>
<script>
const STORE_KEY = 'docfaith_p1_4_decisions_external_v1';
let decisions = JSON.parse(localStorage.getItem(STORE_KEY) || '{}');
let cache = {};
let activeTab = 'images';
let page = 0;

async function loadTab(tab) {
  if (!cache[tab]) {
    const res = await fetch(`data/${tab}.json`);
    cache[tab] = await res.json();
  }
  return cache[tab];
}

function decisionControls(itemKey, fields) {
  const cur = decisions[itemKey] || {};
  return fields.map(f => {
    const opts = f.options.map(o => `<option value="${o}" ${cur[f.key]===o?'selected':''}>${o || f.key+':pending'}</option>`).join('');
    return `<label style="display:block;margin-bottom:2px;"><select data-key="${itemKey}" data-field="${f.key}" class="decSel">${opts}</select></label>`;
  }).join('') + `<input type="text" data-key="${itemKey}" data-field="note" class="decNote" placeholder="note" value="${(cur.note||'').replace(/"/g,'&quot;')}" style="width:140px;">`;
}

function filteredRows(rows) {
  const q = document.getElementById('searchInput').value.trim().toLowerCase();
  if (!q) return rows;
  return rows.filter(r => JSON.stringify(r).toLowerCase().includes(q));
}

async function render() {
  const rows = filteredRows(await loadTab(activeTab));
  const ps = parseInt(document.getElementById('pageSizeSel').value, 10);
  const totalPages = Math.max(1, Math.ceil(rows.length / ps));
  if (page >= totalPages) page = totalPages - 1;
  const slice = rows.slice(page * ps, (page + 1) * ps);
  document.getElementById('pageInfo').textContent = `Page ${page+1} / ${totalPages} (${rows.length} rows)`;
  const decCount = Object.keys(decisions).length;
  document.getElementById('statusText').textContent = `Recorded decisions: ${decCount} (persisted outside generated dir on export)`;

  let html = '<table><thead><tr>';
  if (activeTab === 'images') {
    html += '<th>Image</th><th>Identity</th><th>Metadata & Flags</th><th>Decisions</th></tr></thead><tbody>';
    for (const r of slice) {
      html += `<tr>
        <td><img class="thumb" loading="lazy" src="${r.image_rel_path}"></td>
        <td><b>${r.canonical_image_id}</b><br>src=${r.source}<br>split=${r.split_group_id}<br>dup=${r.duplicate_group_id}</td>
        <td>${r.width}x${r.height} | lang=${r.language} (unverified)<br>pii=${JSON.stringify(r.pii_flags)}</td>
        <td>${decisionControls('img:'+r.canonical_image_id, [
          {key:'privacy', options:['','no_pii_verified','pii_present','redacted_verified']},
          {key:'language', options:['','vi','en','mixed']},
          {key:'task_eligibility', options:['','eligible','ineligible']}
        ])}</td></tr>`;
    }
  } else if (activeTab === 'regions') {
    html += '<th>Crop</th><th>ID & Source</th><th>Transcription & BBox</th><th>Decisions</th></tr></thead><tbody>';
    for (const r of slice) {
      html += `<tr>
        <td><img class="thumb" loading="lazy" src="${r.crop_rel_path}"></td>
        <td><b>${r.id}</b><br>${r.source} | ${r.canonical_image_id}</td>
        <td><pre style="margin:0;white-space:pre-wrap;">${r.text}</pre><small>bbox=${JSON.stringify(r.bbox)} | ${r.crop_w}x${r.crop_h}</small></td>
        <td>${decisionControls('reg:'+r.id, [
          {key:'annotation', options:['','correct','incorrect','unreadable']},
          {key:'language', options:['','vi','en','numeric']}
        ])}</td></tr>`;
    }
  } else if (activeTab === 'qa') {
    html += '<th>Image</th><th>Question ID</th><th>Question / Answer / BBox</th><th>Decisions</th></tr></thead><tbody>';
    for (const r of slice) {
      html += `<tr>
        <td><img class="thumb" loading="lazy" src="${r.image_rel_path}"></td>
        <td><b>${r.id}</b><br>${r.canonical_image_id}<br>sub_task=${r.sub_task}</td>
        <td><b>Q:</b> ${r.prompt}<br><b>A:</b> ${r.gt}<br><small>bbox_1000=${JSON.stringify(r.bbox_1000)} | bbox_px=${JSON.stringify(r.bbox_px)}</small></td>
        <td>${decisionControls('qa:'+r.id, [
          {key:'annotation', options:['','correct','incorrect']},
          {key:'evidence', options:['','correct','incorrect']},
          {key:'language', options:['','en','vi']}
        ])}</td></tr>`;
    }
  } else if (activeTab === 'sroie_entities') {
    html += '<th>ID & Field</th><th>Value & Match</th><th>Evidence</th><th>Decisions</th></tr></thead><tbody>';
    for (const r of slice) {
      html += `<tr>
        <td><b>${r.doc_id}</b><br>field=${r.field}</td>
        <td>${r.value}<br><span class="badge ${r.match_type==='unmatched'?'bad':r.match_type==='ambiguous'?'warn':''}">${r.match_type}</span></td>
        <td><small>regions=${JSON.stringify(r.matched_region_indices)} | union=${JSON.stringify(r.union_bbox)}</small></td>
        <td>${decisionControls('ent:'+r.doc_id+':'+r.field, [
          {key:'annotation', options:['','correct','incorrect']},
          {key:'evidence', options:['','correct','missing','ambiguous']}
        ])}</td></tr>`;
    }
  } else {
    html += '<th>Pair</th><th>Metrics</th><th>Classification</th><th>Adjudication</th></tr></thead><tbody>';
    for (const r of slice) {
      const pk = r.canonical_image_id_a + '__' + r.canonical_image_id_b;
      html += `<tr>
        <td>${r.source_a}:${r.canonical_image_id_a}<br>${r.source_b}:${r.canonical_image_id_b}</td>
        <td>dhash=${r.dhash_dist} | ahash=${r.ahash_dist} | ar_diff=${r.aspect_ratio_diff}<br>text_mode=${r.text_comparison_mode} | jacc=${r.text_token_jaccard}</td>
        <td><span class="badge">${r.classification}</span><br>merge_for_split=${r.merge_for_split}</td>
        <td>${decisionControls('dup:'+pk, [
          {key:'duplicate', options:['','not_duplicate','near_duplicate','exact_duplicate','same_template']}
        ])}</td></tr>`;
    }
  }
  html += '</tbody></table>';
  document.getElementById('content').innerHTML = html;
  document.querySelectorAll('.decSel,.decNote').forEach(el => {
    el.onchange = () => {
      const k = el.dataset.key, f = el.dataset.field;
      if (!decisions[k]) decisions[k] = {};
      decisions[k][f] = el.value;
      localStorage.setItem(STORE_KEY, JSON.stringify(decisions));
      document.getElementById('statusText').textContent = `Recorded decisions: ${Object.keys(decisions).length}`;
    };
  });
}

document.querySelectorAll('.tab').forEach(btn => {
  btn.onclick = () => {
    document.querySelectorAll('.tab').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    activeTab = btn.dataset.tab;
    page = 0;
    render();
  };
});
document.getElementById('searchInput').oninput = () => { page = 0; render(); };
document.getElementById('pageSizeSel').onchange = () => { page = 0; render(); };
document.getElementById('prevPage').onclick = () => { if (page > 0) { page--; render(); } };
document.getElementById('nextPage').onclick = () => { page++; render(); };
document.getElementById('exportBtn').onclick = () => {
  const blob = new Blob([JSON.stringify({schema:'p1_4_review_decisions_v1', decisions}, null, 2)], {type:'application/json'});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'p1_4_decisions.json';
  a.click();
};
document.getElementById('importInput').onchange = async (e) => {
  const file = e.target.files[0];
  if (!file) return;
  const obj = JSON.parse(await file.text());
  decisions = Object.assign({}, decisions, obj.decisions || obj);
  localStorage.setItem(STORE_KEY, JSON.stringify(decisions));
  render();
};
render();
</script>
</body>
</html>
"""
    (ui_dir / "index.html").write_text(html_doc, encoding="utf8")


def build_p1_4(
    review_root: Path, p13_root: Path, out_root: Path, decisions_dir: Path
) -> dict:
    ds_root = out_root / "datasets"
    ds_root.mkdir(parents=True, exist_ok=True)

    # 1. Load all 498 canonical images (100 VietFinTab + 100 SROIE + 298 MMDocBench)
    all_images: list[dict] = []
    ocr_tokens_by_cid: dict[str, set[str]] = {}
    img_path_by_cid: dict[str, Path] = {}
    review_rows_by_src: dict[str, list[dict]] = {}

    for src in ("vietfin", "sroie"):
        rows = load_jsonl(review_root / src / "review.jsonl")
        review_rows_by_src[src] = rows
        for r in rows:
            p = review_root / src / r["image"]
            raw = p.read_bytes()
            h = compute_hashes_from_bytes(raw)
            cid = canonical_image_id(h["pixel_sha256"])
            issuer = r["annotation"]["issuer"] if src == "vietfin" else None
            txt = " ".join(reg["text"] for reg in r["annotation"]["regions"])
            pii = scan_pii([txt])
            lang = detect_language(txt)
            img_path_by_cid[cid] = p
            ocr_tokens_by_cid[cid] = set(normalize_alnum(txt).split())
            all_images.append(
                {
                    "canonical_image_id": cid,
                    "source": src,
                    "revision": r["revision"],
                    "source_id": r["source_id"],
                    "review_id": r["id"],
                    "issuer_id": issuer,
                    "language": lang,
                    "pii_flags": pii,
                    "image_rel_path": f"../../review-v1/{src}/{r['image']}",
                    **h,
                }
            )

    mmdoc_qa = load_jsonl(p13_root / "mmdoc_canonical_827.jsonl")
    mmdoc_seen: dict[str, dict] = {}
    mmdoc_texts_by_cid: dict[str, list[str]] = defaultdict(list)
    for row in mmdoc_qa:
        cid = row["canonical_image_id"]
        mmdoc_texts_by_cid[cid].append(row["prompt"])
        mmdoc_texts_by_cid[cid].append(row["gt"])
        if cid not in mmdoc_seen:
            fname = Path(row["image"]).name
            p = p13_root / "mmdoc_images" / fname
            raw = p.read_bytes()
            h = compute_hashes_from_bytes(raw)
            img_path_by_cid[cid] = p
            mmdoc_seen[cid] = {
                "canonical_image_id": cid,
                "source": "mmdoc",
                "revision": row["revision"],
                "source_id": cid,
                "review_id": cid,
                "issuer_id": None,
                "image_rel_path": f"../../p1-3-v1/mmdoc_images/{fname}",
                **h,
            }
    for cid, rec in sorted(mmdoc_seen.items()):
        txt = " ".join(mmdoc_texts_by_cid[cid])
        rec["language"] = detect_language(txt)
        rec["pii_flags"] = scan_pii(mmdoc_texts_by_cid[cid])
        ocr_tokens_by_cid[cid] = set(normalize_alnum(txt).split())
        all_images.append(rec)

    all_images.sort(key=lambda r: (r["source"], r["canonical_image_id"]))
    assert len(all_images) == 498, f"expected 498 canonical images, got {len(all_images)}"

    # 2. Global 498-image dHash <= 6 duplicate audit
    dup_pairs: list[dict] = []
    confirmed_dup_edges: list[tuple[str, str]] = []
    split_edges: list[tuple[str, str]] = []
    n = len(all_images)
    for i in range(n):
        ra = all_images[i]
        for j in range(i + 1, n):
            rb = all_images[j]
            dh = hamming_hex(ra["dhash"], rb["dhash"])
            if dh <= 6:
                cp = classify_pair_498(
                    ra,
                    rb,
                    ocr_tokens_by_cid[ra["canonical_image_id"]],
                    ocr_tokens_by_cid[rb["canonical_image_id"]],
                    dh,
                )
                dup_pairs.append(cp)
                if cp["classification"] in (
                    "confirmed_near_duplicate",
                    "mmdoc_confirmed_near_duplicate",
                ):
                    confirmed_dup_edges.append(
                        (ra["canonical_image_id"], rb["canonical_image_id"])
                    )
                if cp["merge_for_split"]:
                    split_edges.append(
                        (ra["canonical_image_id"], rb["canonical_image_id"])
                    )

    # Keep all VietFinTab docs per issuer in same split group
    vf_issuers: dict[str, list[str]] = defaultdict(list)
    for rec in all_images:
        if rec["source"] == "vietfin":
            vf_issuers[rec["issuer_id"]].append(rec["canonical_image_id"])
    for _, cids in vf_issuers.items():
        cids.sort()
        for k in range(1, len(cids)):
            split_edges.append((cids[0], cids[k]))

    all_cids = [r["canonical_image_id"] for r in all_images]
    dup_group_map = _union_find(all_cids, confirmed_dup_edges, "dup")
    split_group_map = _union_find(all_cids, split_edges, "split")
    for rec in all_images:
        cid = rec["canonical_image_id"]
        rec["duplicate_group_id"] = dup_group_map[cid]
        rec["split_group_id"] = split_group_map[cid]

    img_by_cid = {r["canonical_image_id"]: r for r in all_images}

    # 3. Extract deterministic region-level OCR crops (VietFinTab: 4,860, SROIE: 5,392)
    def build_region_ocr(src: str, prompt_default: str) -> tuple[dict, list[dict]]:
        d = ds_root / f"{src}_region_ocr"
        img_dir = d / "images"
        img_dir.mkdir(parents=True, exist_ok=True)
        manifests, requests, exclusions, review_regs = [], [], [], []
        for r in sorted(review_rows_by_src[src], key=lambda x: x["id"]):
            src_img = review_root / src / r["image"]
            cid = canonical_image_id(r["pixel_sha256"])
            imeta = img_by_cid[cid]
            stem = r["source_id"].split("/")[-1]
            tid = f"{src}-{imeta['issuer_id']}" if imeta["issuer_id"] else f"{src}-receipt-{imeta['duplicate_group_id']}"
            with Image.open(src_img) as im:
                im.load()
                rgb = im.convert("RGB")
                w, h = rgb.size
                for ridx, reg in enumerate(r["annotation"]["regions"]):
                    bbox = reg["bbox"]
                    text = reg["text"]
                    sid = f"{src}-reg-{r['id'][:12]}-{ridx:04d}"
                    if not isinstance(text, str) or not check_box(bbox, w, h):
                        exclusions.append({"id": sid, "doc_id": cid, "reason": "invalid_region_or_bbox"})
                        continue
                    x1, y1, x2, y2 = [int(round(v)) for v in bbox]
                    if not (0 <= x1 < x2 <= w and 0 <= y1 < y2 <= h):
                        exclusions.append({"id": sid, "doc_id": cid, "reason": "invalid_rounded_crop"})
                        continue
                    crop = rgb.crop((x1, y1, x2, y2))
                    cw, ch = crop.size
                    if cw <= 0 or ch <= 0:
                        exclusions.append({"id": sid, "doc_id": cid, "reason": "zero_area_crop"})
                        continue
                    crop_rel = f"images/{sid}.png"
                    crop.save(d / crop_rel, format="PNG")
                    lang = "vi" if src == "vietfin" else "en"
                    prompt = REGION_OCR_PROMPT_VI if lang == "vi" else prompt_default
                    pii_flag = scan_pii([text])
                    pii_status = "potential_pii_flagged" if pii_flag else "unknown"
                    req = {
                        "id": sid,
                        "image": crop_rel,
                        "task": "ocr",
                        "prompt": prompt,
                        "language": lang,
                    }
                    requests.append(req)
                    manifests.append(
                        {
                            **req,
                            "doc_id": cid,
                            "canonical_image_id": cid,
                            "cluster_id": imeta["split_group_id"],
                            "split_group_id": imeta["split_group_id"],
                            "template_id": tid,
                            "parent_id": cid,
                            "source": src,
                            "revision": r["revision"],
                            "split": "p1_candidate",
                            "variant": "O",
                            "origin": "real",
                            "source_access": "restricted",
                            "pii_status": pii_status,
                            "gt": text,
                            "orig_bbox": bbox,
                            "crop_width": cw,
                            "crop_height": ch,
                        }
                    )
                    review_regs.append(
                        {
                            "id": sid,
                            "source": src,
                            "canonical_image_id": cid,
                            "crop_rel_path": f"../datasets/{src}_region_ocr/{crop_rel}",
                            "text": text,
                            "bbox": bbox,
                            "crop_w": cw,
                            "crop_h": ch,
                        }
                    )
        write(d / "manifest.jsonl", manifests)
        write(d / "requests.jsonl", requests)
        write(d / "exclusions.jsonl", exclusions)
        return (
            {
                "total": len(manifests),
                "excluded": len(exclusions),
                "unique_docs": len({m["canonical_image_id"] for m in manifests}),
                "distinct_clusters": len({m["cluster_id"] for m in manifests}),
            },
            review_regs,
        )

    vf_ocr_stats, vf_review_regs = build_region_ocr("vietfin", REGION_OCR_PROMPT_EN)
    sr_ocr_stats, sr_review_regs = build_region_ocr("sroie", REGION_OCR_PROMPT_EN)

    # 4. Build SROIE Standard KIE (header_only) and Grounded KIE (diagnostic)
    def build_sroie_kie() -> tuple[dict, dict, list[dict]]:
        std_dir = ds_root / "sroie_kie_standard"
        grd_dir = ds_root / "sroie_kie_grounded"
        (std_dir / "images").mkdir(parents=True, exist_ok=True)
        (grd_dir / "images").mkdir(parents=True, exist_ok=True)
        std_m, std_r, grd_m, grd_r, rev_ents = [], [], [], [], []
        for r in sorted(review_rows_by_src["sroie"], key=lambda x: x["id"]):
            src_img = review_root / "sroie" / r["image"]
            cid = canonical_image_id(r["pixel_sha256"])
            imeta = img_by_cid[cid]
            ents = r["annotation"]["entities"]
            regs = r["annotation"]["regions"]
            gold_header = {"header": {k: ents[k] for k in ("company", "address", "date", "total")}}
            pii_flag = scan_pii([str(v) for v in ents.values()])
            pii_status = "potential_pii_flagged" if pii_flag else "unknown"
            matches = {
                f: match_sroie_entity(f, ents[f], regs)
                for f in ("company", "address", "date", "total")
            }
            for f, m in matches.items():
                rev_ents.append(
                    {
                        "doc_id": cid,
                        "field": f,
                        "value": ents[f],
                        "match_type": m["match_type"],
                        "matched_region_indices": m["matched_region_indices"],
                        "union_bbox": m["union_bbox"],
                    }
                )
            rel_img = f"images/{cid}.jpg"
            link_or_copy(src_img, std_dir / rel_img)
            sid = f"sroie-kie-{cid[4:]}"
            req = {
                "id": sid,
                "image": rel_img,
                "task": "kie",
                "prompt": KIE_STD_PROMPT_EN,
                "language": "en",
            }
            std_r.append(req)
            std_m.append(
                {
                    **req,
                    "doc_id": cid,
                    "canonical_image_id": cid,
                    "cluster_id": imeta["split_group_id"],
                    "split_group_id": imeta["split_group_id"],
                    "template_id": f"sroie-receipt-{imeta['duplicate_group_id']}",
                    "parent_id": cid,
                    "source": "sroie",
                    "revision": r["revision"],
                    "split": "p1_candidate",
                    "variant": "O",
                    "origin": "real",
                    "source_access": "restricted",
                    "pii_status": pii_status,
                    "kie_profile": "header_only",
                    "gt": gold_header,
                }
            )
            all_non_ambig = all(
                matches[f]["match_type"] not in ("unmatched", "ambiguous")
                for f in ("company", "address", "date", "total")
            )
            if all_non_ambig:
                link_or_copy(src_img, grd_dir / rel_img)
                gid = f"sroie-gkie-{cid[4:]}"
                greq = {
                    "id": gid,
                    "image": rel_img,
                    "task": "kie",
                    "prompt": KIE_GRD_PROMPT_EN,
                    "language": "en",
                }
                grd_r.append(greq)
                grd_m.append(
                    {
                        **greq,
                        "doc_id": cid,
                        "canonical_image_id": cid,
                        "cluster_id": imeta["split_group_id"],
                        "split_group_id": imeta["split_group_id"],
                        "template_id": f"sroie-receipt-{imeta['duplicate_group_id']}",
                        "parent_id": cid,
                        "source": "sroie",
                        "revision": r["revision"],
                        "split": "p1_diagnostic",
                        "variant": "O",
                        "origin": "real",
                        "source_access": "restricted",
                        "pii_status": pii_status,
                        "kie_profile": "header_only",
                        "diagnostic_only": True,
                        "gt": gold_header,
                    }
                )
        write(std_dir / "manifest.jsonl", std_m)
        write(std_dir / "requests.jsonl", std_r)
        write(grd_dir / "manifest.jsonl", grd_m)
        write(grd_dir / "requests.jsonl", grd_r)
        return (
            {"total": len(std_m), "distinct_clusters": len({m["cluster_id"] for m in std_m})},
            {"total": len(grd_m), "diagnostic_only": True},
            rev_ents,
        )

    sroie_std_stats, sroie_grd_stats, sroie_rev_ents = build_sroie_kie()

    # 5. Build MMDocBench VQA & Grounded VQA (contained images/ via hardlinks)
    vqa_dir = ds_root / "mmdoc_vqa"
    gvqa_dir = ds_root / "mmdoc_gvqa"
    (vqa_dir / "images").mkdir(parents=True, exist_ok=True)
    (gvqa_dir / "images").mkdir(parents=True, exist_ok=True)
    vqa_m, vqa_r, gvqa_m, gvqa_r, rev_qa = [], [], [], [], []
    for row in sorted(mmdoc_qa, key=lambda x: x["source_document_id"]):
        cid = row["canonical_image_id"]
        imeta = img_by_cid[cid]
        src_img = img_path_by_cid[cid]
        rel_img = f"images/{src_img.name}"
        link_or_copy(src_img, vqa_dir / rel_img)
        link_or_copy(src_img, gvqa_dir / rel_img)
        pii_status = "potential_pii_flagged" if row["pii_flags"] else "unknown"
        qid = row["question_id"]
        lang = row["language"] if row["language"] in ("vi", "en") else "en"
        ans0 = row["answers"][0]
        vreq = {
            "id": f"mmdoc-vqa-{row['source_document_id']}",
            "image": rel_img,
            "task": "vqa",
            "prompt": row["prompt"],
            "language": lang,
        }
        vqa_r.append(vreq)
        vqa_m.append(
            {
                **vreq,
                "doc_id": cid,
                "canonical_image_id": cid,
                "cluster_id": imeta["split_group_id"],
                "split_group_id": imeta["split_group_id"],
                "template_id": row["template_id"],
                "parent_id": cid,
                "question_id": qid,
                "source": "mmdoc",
                "revision": row["revision"],
                "split": "p1_candidate",
                "variant": "O",
                "origin": "real",
                "source_access": "restricted",
                "pii_status": pii_status,
                "task_profile": "answer_only_vqa",
                "gt": row["gt"],
            }
        )
        greq = {
            "id": f"mmdoc-gvqa-{row['source_document_id']}",
            "image": rel_img,
            "task": "vqa",
            "prompt": row["prompt"] + " Also return the evidence bounding box in pixel coordinates.",
            "language": lang,
        }
        gvqa_r.append(greq)
        gvqa_m.append(
            {
                **greq,
                "doc_id": cid,
                "canonical_image_id": cid,
                "cluster_id": imeta["split_group_id"],
                "split_group_id": imeta["split_group_id"],
                "template_id": row["template_id"],
                "parent_id": cid,
                "question_id": qid,
                "source": "mmdoc",
                "revision": row["revision"],
                "split": "p1_candidate",
                "variant": "O",
                "origin": "real",
                "source_access": "restricted",
                "pii_status": pii_status,
                "task_profile": "grounded_vqa",
                "gt": row["gt"],
                "bbox_1000": ans0["bbox_1000"],
                "bbox": ans0["bbox_px"],
            }
        )
        rev_qa.append(
            {
                "id": qid,
                "canonical_image_id": cid,
                "sub_task": row["sub_task"],
                "image_rel_path": f"../datasets/mmdoc_vqa/{rel_img}",
                "prompt": row["prompt"],
                "gt": row["gt"],
                "bbox_1000": ans0["bbox_1000"],
                "bbox_px": ans0["bbox_px"],
            }
        )
    write(vqa_dir / "manifest.jsonl", vqa_m)
    write(vqa_dir / "requests.jsonl", vqa_r)
    write(gvqa_dir / "manifest.jsonl", gvqa_m)
    write(gvqa_dir / "requests.jsonl", gvqa_r)

    # 6. Structural validation on ALL 6 datasets (allow_unverified=True passes,
    #    default strict allow_unverified=False MUST fail because nothing is authorized!)
    validation_results = {}
    for name in (
        "vietfin_region_ocr",
        "sroie_region_ocr",
        "sroie_kie_standard",
        "sroie_kie_grounded",
        "mmdoc_vqa",
        "mmdoc_gvqa",
    ):
        mpath = ds_root / name / "manifest.jsonl"
        rpath = ds_root / name / "requests.jsonl"
        rows = validate(mpath, allow_unverified=True)
        # Ensure strict authorization check rejects unverified records
        strict_rejected = False
        try:
            validate(mpath, allow_unverified=False)
        except ValueError:
            strict_rejected = True
        # Ensure every request image resolves strictly inside dataset root
        root = rpath.resolve().parent
        reqs = load_jsonl(rpath)
        bad_paths = sum(
            1
            for q in reqs
            if not (root / q["image"]).resolve().is_relative_to(root)
            or not (root / q["image"]).resolve().is_file()
        )
        validation_results[name] = {
            "manifest_rows": len(rows),
            "request_rows": len(reqs),
            "structural_valid": True,
            "strict_authorization_rejected": strict_rejected,
            "broken_or_escaped_image_paths": bad_paths,
        }

    # Global duplicate audit summary
    pair_src_counts = dict(
        sorted(
            Counter(
                f"{min(p['source_a'], p['source_b'])}/{max(p['source_a'], p['source_b'])}"
                for p in dup_pairs
            ).items()
        )
    )
    pair_class_counts = dict(sorted(Counter(p["classification"] for p in dup_pairs).items()))
    dup_audit = {
        "total_canonical_images": len(all_images),
        "total_dhash_le_6_pairs": len(dup_pairs),
        "by_source_pair": pair_src_counts,
        "by_classification": pair_class_counts,
        "distinct_split_groups_all_498": len(set(split_group_map.values())),
        "pairs": dup_pairs,
    }

    readiness = {
        "phase": "P1.4",
        "ENGINEERING_READY": all(
            v["structural_valid"]
            and v["strict_authorization_rejected"]
            and v["broken_or_escaped_image_paths"] == 0
            for v in validation_results.values()
        ),
        "INFERENCE_AUTHORIZED": False,
            "CROSS_PROJECT_CLEARANCE": "BLOCKED_PENDING_LINEAGE_REVIEW",
        "approved_for_inference": 0,
        "datasets": {
            "vietfin_region_ocr": vf_ocr_stats,
            "sroie_region_ocr": sr_ocr_stats,
            "sroie_kie_standard": sroie_std_stats,
            "sroie_kie_grounded": sroie_grd_stats,
            "mmdoc_vqa": {"total": len(vqa_m), "unique_images": len({m["canonical_image_id"] for m in vqa_m})},
            "mmdoc_gvqa": {"total": len(gvqa_m), "unique_images": len({m["canonical_image_id"] for m in gvqa_m})},
        },
        "validation": validation_results,
        "global_duplicate_audit": {
            "total_canonical_images": len(all_images),
            "total_dhash_le_6_pairs": len(dup_pairs),
            "by_source_pair": pair_src_counts,
            "by_classification": pair_class_counts,
            "distinct_split_groups_all_498": len(set(split_group_map.values())),
        },
    }

    write_json(out_root / "duplicate_audit_498.json", dup_audit)
    write_json(out_root / "readiness_report.json", readiness)

    review_payload = {
        "summary": readiness,
        "images": [
            {
                "canonical_image_id": r["canonical_image_id"],
                "source": r["source"],
                "split_group_id": r["split_group_id"],
                "duplicate_group_id": r["duplicate_group_id"],
                "width": r["width"],
                "height": r["height"],
                "language": r["language"],
                "pii_flags": r["pii_flags"],
                "image_rel_path": r["image_rel_path"],
            }
            for r in all_images
        ],
        "regions": vf_review_regs + sr_review_regs,
        "qa": rev_qa,
        "sroie_entities": sroie_rev_ents,
        "duplicates": dup_pairs,
    }
    write_review_ui(out_root, review_payload, decisions_dir)

    inventory = {
        str(p.relative_to(out_root)): file_sha256(p)
        for p in sorted(out_root.rglob("*"))
        if p.is_file() and p.name != "status.json"
    }
    write_json(
        out_root / "status.json",
        {
            "phase": "P1.4",
            "ENGINEERING_READY": readiness["ENGINEERING_READY"],
            "INFERENCE_AUTHORIZED": False,
            "CROSS_PROJECT_CLEARANCE": "BLOCKED_PENDING_LINEAGE_REVIEW",
            "outputs_sha256": inventory,
        },
    )
    return readiness


def main() -> None:
    os.umask(0o077)
    parser = argparse.ArgumentParser(description="P1.4 final benchmark integration")
    parser.add_argument("--review-root", type=Path, default=REVIEW_ROOT)
    parser.add_argument("--p13-root", type=Path, default=P13_ROOT)
    parser.add_argument("--out-root", type=Path, default=OUT_ROOT)
    parser.add_argument("--decisions-dir", type=Path, default=DECISIONS_DIR)
    parser.add_argument("--check-deterministic", action="store_true")
    args = parser.parse_args()

    with tempfile.TemporaryDirectory(dir=args.out_root.parent) as tmp:
        stage = Path(tmp) / "p1_4"
        summary = build_p1_4(args.review_root, args.p13_root, stage, args.decisions_dir)
        if args.out_root.exists():
            def inv(d: Path) -> dict[str, str]:
                return {
                    str(p.relative_to(d)): file_sha256(p)
                    for p in sorted(d.rglob("*"))
                    if p.is_file()
                }
            if args.check_deterministic and inv(stage) != inv(args.out_root):
                raise ValueError("non-deterministic P1.4 output detected")
            backup = Path(tmp) / "old"
            args.out_root.rename(backup)
            stage.rename(args.out_root)
        else:
            stage.rename(args.out_root)

    print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
