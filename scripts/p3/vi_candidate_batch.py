"""P3.4 Lane B (v2) — Column-aware, unambiguous Vietnamese candidate annotation builder.

Fixes human-review feedback: financial tables have MULTIPLE numeric columns (e.g., years/periods).
Every KIE and VQA candidate now requires BOTH:
  - an unambiguous ROW label on the same horizontal band, AND
  - a matching COLUMN header directly above the numeric cell (x-center alignment).
Cells without a clear column header are skipped rather than emitting ambiguous questions.
"""
from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from pathlib import Path

BUILD_DIR = Path("private/p3/canonical/p3-b8b76404f1")
OUT_DIR = Path("private/p3/annotations/vi_candidates_p3_4")
OUT_DIR.mkdir(parents=True, exist_ok=True)

NUM_RE = re.compile(r"^[+-]?\d{1,3}(?:[.,]\d{3})*(?:[.,]\d+)?%?$")
YEAR_OR_HEADER_RE = re.compile(r"(20\d{2}|19\d{2}|quý|tháng|năm|đầu kỳ|cuối kỳ|đầu năm|cuối năm|kỳ này|kỳ trước|vnd|triệu|tỷ|tổng|mã|số)", re.I)

def load_jsonl(p: Path):
    with p.open("r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                yield json.loads(line)

def box_from_region(r: dict) -> list[float] | None:
    b = r.get("bbox")
    if isinstance(b, list) and len(b) == 4 and all(isinstance(x, (int, float)) for x in b):
        return [float(x) for x in b]
    return None

def x_overlap(a: list[float], b: list[float]) -> float:
    return max(0.0, min(a[2], b[2]) - max(a[0], b[0]))

def merge_stacked_header_lines(header_cands: list[tuple[dict, list[float]]]) -> list[tuple[str, list[float]]]:
    """Merge vertically stacked header text boxes belonging to the same column."""
    # Sort top-to-bottom, left-to-right
    items = sorted(header_cands, key=lambda pair: (pair[1][1], pair[1][0]))
    groups: list[list[tuple[str, list[float]]]] = []
    for hr, hb in items:
        txt = hr["text_nfc"].strip()
        hx = (hb[0] + hb[2]) / 2.0
        placed = False
        for g in groups:
            g_last_txt, g_last_box = g[-1]
            gx = (g_last_box[0] + g_last_box[2]) / 2.0
            v_gap = hb[1] - g_last_box[3]
            ov = x_overlap(hb, g_last_box)
            min_w = max(1.0, min(hb[2] - hb[0], g_last_box[2] - g_last_box[0]))
            # Same column if stacked closely below with good horizontal overlap or close center
            if -6.0 <= v_gap <= 16.0 and (ov / min_w >= 0.45 or abs(hx - gx) <= 22.0):
                g.append((txt, hb))
                placed = True
                break
        if not placed:
            groups.append([(txt, hb)])
    merged = []
    for g in groups:
        full_txt = " ".join(t for t, _ in g)
        x1 = min(b[0] for _, b in g)
        y1 = min(b[1] for _, b in g)
        x2 = max(b[2] for _, b in g)
        y2 = max(b[3] for _, b in g)
        merged.append((full_txt, [x1, y1, x2, y2]))
    return merged


def find_column_header(num_box: list[float], merged_headers: list[tuple[str, list[float]]]) -> tuple[str, list[float]] | None:
    """Find the merged column header directly above num_box with strongest horizontal alignment."""
    nx = (num_box[0] + num_box[2]) / 2.0
    best = None
    best_score = -1.0
    for txt, hb in merged_headers:
        if hb[3] >= num_box[1]:
            continue
        ov = x_overlap(num_box, hb)
        hx = (hb[0] + hb[2]) / 2.0
        dist = abs(nx - hx)
        if ov <= 0 and dist > max(40.0, (hb[2] - hb[0]) * 0.6):
            continue
        score = ov * 2.0 - dist + hb[3] * 0.05
        if score > best_score:
            best_score = score
            best = (txt, hb)
    return best

def main() -> None:
    docs = {}
    for d in load_jsonl(BUILD_DIR / "documents.jsonl"):
        if (
            d.get("source_dataset") == "VietFinTab"
            and d.get("language") == "vi"
            and d.get("annotation_types", {}).get("ocr_regions") == "available"
            and d.get("duplicate_of") is None
        ):
            docs[d["canonical_document_id"]] = d

    regions_by_doc: dict[str, list[dict]] = defaultdict(list)
    for row in load_jsonl(BUILD_DIR / "annotations" / "ocr.jsonl"):
        did = row.get("canonical_document_id")
        if did in docs:
            regions_by_doc[did].extend(row.get("regions") or [])

    doc_ids = sorted(regions_by_doc.keys())
    fam_counts = Counter()
    ocr_cands, kie_cands, ao_cands, gvqa_cands = [], [], [], []
    eligible_docs = 0

    for did in doc_ids:
        d = docs[did]
        fam = d.get("document_family_id", did)
        regs = [r for r in regions_by_doc[did] if (r.get("text_nfc") or "").strip() and box_from_region(r)]
        if len(regs) < 6:
            continue
        w, h = d.get("image_width"), d.get("image_height")

        # Identify candidate header regions in top 35% of image
        header_cands = []
        for r in regs:
            b = box_from_region(r)
            txt = (r.get("text_nfc") or "").strip()
            if b and b[3] <= h * 0.35 and (YEAR_OR_HEADER_RE.search(txt) or (not NUM_RE.match(txt) and len(txt) <= 32)):
                header_cands.append((r, b))
        if not header_cands:
            continue

        merged_headers = merge_stacked_header_lines(header_cands)

        # Left-aligned non-numeric row labels (below header band)
        min_header_y = min(b[1] for _, b in header_cands)
        body_regs = [(r, box_from_region(r)) for r in regs if box_from_region(r)[1] > min_header_y + 12]
        text_regs = [(r, b) for r, b in body_regs if not NUM_RE.match((r.get("text_nfc") or "").strip()) and len((r.get("text_nfc") or "").strip()) >= 4 and b[0] <= w * 0.55]
        num_regs = [(r, b) for r, b in body_regs if NUM_RE.match((r.get("text_nfc") or "").strip())]

        triples = []
        seen_rc = set()
        for lr, lb in text_regs:
            ly = (lb[1] + lb[3]) / 2.0
            row_label = lr["text_nfc"].strip()
            for nr, nb in num_regs:
                if nb[0] <= lb[2]:
                    continue
                ny = (nb[1] + nb[3]) / 2.0
                if abs(ny - ly) > 10.0:
                    continue
                hdr = find_column_header(nb, merged_headers)
                if not hdr:
                    continue
                col_header = hdr[0]
                if col_header.lower() == row_label.lower():
                    continue
                rc_key = (row_label.lower(), col_header.lower())
                if rc_key in seen_rc:
                    continue
                seen_rc.add(rc_key)
                triples.append((lr, col_header, nr, lb, hdr[1], nb))

        if not triples:
            continue
        eligible_docs += 1
        if fam_counts[fam] >= 3:
            continue
        fam_counts[fam] += 1

        if len(ocr_cands) < 150:
            ocr_cands.append({
                "candidate_id": f"p34v2-vi-ocr-{len(ocr_cands):04d}",
                "canonical_document_id": did,
                "document_family_id": fam,
                "source_dataset": "VietFinTab",
                "license_status": d.get("license_status"),
                "language": "vi",
                "task": "ocr",
                "image_path": d["image_path"],
                "image_width": w,
                "image_height": h,
                "n_regions": len(regs),
                "provenance": "deterministic_candidate_v2_row_col",
                "review_status": "pending_human_review",
                "human_verified": False,
            })

        if len(kie_cands) < 150:
            fields = [
                {
                    "key": f'{t[0]["text_nfc"].strip()} | {t[1]}',
                    "value": t[2]["text_nfc"].strip(),
                    "key_bbox": t[3],
                    "col_bbox": t[4],
                    "value_bbox": t[5],
                }
                for t in triples[:3]
            ]
            kie_cands.append({
                "candidate_id": f"p34v2-vi-kie-{len(kie_cands):04d}",
                "canonical_document_id": did,
                "document_family_id": fam,
                "source_dataset": "VietFinTab",
                "license_status": d.get("license_status"),
                "language": "vi",
                "task": "kie",
                "image_path": d["image_path"],
                "image_width": w,
                "image_height": h,
                "fields": fields,
                "provenance": "deterministic_candidate_v2_row_col",
                "review_status": "pending_human_review",
                "human_verified": False,
            })

        for p_idx, (lr, col_header, nr, lb, hb, nb) in enumerate(triples[:2]):
            row_label = lr["text_nfc"].strip()
            val = nr["text_nfc"].strip()
            q = (
                f'Trong bảng tài chính này, giá trị của mục "{row_label}" '
                f'tại cột "{col_header}" là bao nhiêu? Chỉ trả về giá trị.'
            )
            if len(ao_cands) < 300:
                ao_cands.append({
                    "candidate_id": f"p34v2-vi-aovqa-{len(ao_cands):04d}",
                    "canonical_document_id": did,
                    "document_family_id": fam,
                    "source_dataset": "VietFinTab",
                    "license_status": d.get("license_status"),
                    "language": "vi",
                    "task": "vqa_answer_only",
                    "image_path": d["image_path"],
                    "image_width": w,
                    "image_height": h,
                    "question": q,
                    "row_label": row_label,
                    "col_header": col_header,
                    "proposed_answer": val,
                    "provenance": "deterministic_candidate_v2_row_col",
                    "review_status": "pending_human_review",
                    "human_verified": False,
                })
            if p_idx == 0 and len(gvqa_cands) < 150:
                gvqa_cands.append({
                    "candidate_id": f"p34v2-vi-gvqa-{len(gvqa_cands):04d}",
                    "canonical_document_id": did,
                    "document_family_id": fam,
                    "source_dataset": "VietFinTab",
                    "license_status": d.get("license_status"),
                    "language": "vi",
                    "task": "vqa_grounded",
                    "image_path": d["image_path"],
                    "image_width": w,
                    "image_height": h,
                    "question": q,
                    "row_label": row_label,
                    "col_header": col_header,
                    "proposed_answer": val,
                    "proposed_bbox_px": nb,
                    "coord_convention": "pixel_xyxy",
                    "provenance": "deterministic_candidate_v2_row_col",
                    "review_status": "pending_human_review",
                    "human_verified": False,
                })

    for name, rows in [
        ("vi_ocr_candidates.jsonl", ocr_cands),
        ("vi_kie_candidates.jsonl", kie_cands),
        ("vi_vqa_answer_only_candidates.jsonl", ao_cands),
        ("vi_vqa_grounded_candidates.jsonl", gvqa_cands),
    ]:
        with (OUT_DIR / name).open("w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

    summary = {
        "version": "v2_row_and_column_aware",
        "eligible_vietfintab_ocr_docs": eligible_docs,
        "unique_families_sampled": len(fam_counts),
        "candidates": {
            "vi_ocr": len(ocr_cands),
            "vi_kie": len(kie_cands),
            "vi_vqa_answer_only": len(ao_cands),
            "vi_vqa_grounded": len(gvqa_cands),
        },
        "human_verified": 0,
        "status": "P3_4_V2_ANNOTATION_CANDIDATES_READY_PENDING_HUMAN_REVIEW",
    }
    (OUT_DIR / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))

if __name__ == "__main__":
    main()
