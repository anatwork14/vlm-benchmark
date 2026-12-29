"""P3.4 Lane B — Deterministic Vietnamese candidate annotation builder from VietFinTab OCR.

Generates clearly labeled CANDIDATE annotations (NEVER human-verified) under
private/p3/annotations/vi_candidates_p3_4/ for human review:
  - 150 VI OCR candidates
  - 150 VI KIE candidates (row-label -> numeric value with exact OCR bbox)
  - 300 VI answer-only VQA candidates
  - 150 VI grounded VQA candidates (exact pixel [x1, y1, x2, y2] bbox)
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

    # Sort deterministically for reproducibility
    doc_ids = sorted(regions_by_doc.keys())
    fam_counts = Counter()

    ocr_cands, kie_cands, ao_cands, gvqa_cands = [], [], [], []
    eligible_docs = 0

    for did in doc_ids:
        d = docs[did]
        fam = d.get("document_family_id", did)
        regs = [r for r in regions_by_doc[did] if (r.get("text_nfc") or "").strip() and box_from_region(r)]
        if len(regs) < 4:
            continue
        eligible_docs += 1

        # Keep family diversity (max 3 docs per family for candidate batch)
        if fam_counts[fam] >= 3:
            continue
        fam_counts[fam] += 1

        w, h = d.get("image_width"), d.get("image_height")

        # 1. OCR candidate
        if len(ocr_cands) < 150:
            ocr_cands.append({
                "candidate_id": f"p34-vi-ocr-{len(ocr_cands):04d}",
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
                "provenance": "deterministic_candidate_from_ocr",
                "review_status": "pending_human_review",
                "human_verified": False,
            })

        # Find row-aligned (label, numeric_value) pairs on same horizontal band (|y1_a - y1_b| <= 10 px)
        text_regs = [r for r in regs if not NUM_RE.match((r.get("text_nfc") or "").strip()) and len((r.get("text_nfc") or "").strip()) >= 3]
        num_regs = [r for r in regs if NUM_RE.match((r.get("text_nfc") or "").strip())]
        pairs = []
        for lr in text_regs:
            lb = box_from_region(lr)
            if not lb:
                continue
            ly = (lb[1] + lb[3]) / 2.0
            best = None
            best_dx = 1e9
            for nr in num_regs:
                nb = box_from_region(nr)
                if not nb or nb[0] <= lb[2]:
                    continue
                ny = (nb[1] + nb[3]) / 2.0
                if abs(ny - ly) <= 10.0 and (nb[0] - lb[2]) < best_dx:
                    best_dx = nb[0] - lb[2]
                    best = (lr, nr, lb, nb)
            if best:
                pairs.append(best)

        if not pairs:
            continue

        # 2. KIE candidate (up to 1 doc = 1 candidate, 3 fields max)
        if len(kie_cands) < 150:
            fields = [
                {"key": p[0]["text_nfc"].strip(), "value": p[1]["text_nfc"].strip(), "key_bbox": p[2], "value_bbox": p[3]}
                for p in pairs[:3]
            ]
            kie_cands.append({
                "candidate_id": f"p34-vi-kie-{len(kie_cands):04d}",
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
                "provenance": "deterministic_candidate_from_ocr",
                "review_status": "pending_human_review",
                "human_verified": False,
            })

        # 3. Answer-only VQA (up to 2 per doc -> 300 total) & Grounded VQA (up to 1 per doc -> 150 total)
        for p_idx, (lr, nr, lb, nb) in enumerate(pairs[:2]):
            label = lr["text_nfc"].strip()
            val = nr["text_nfc"].strip()
            q = f'Trong bảng tài chính này, giá trị số ứng với mục "{label}" là bao nhiêu? Chỉ trả về giá trị.'
            if len(ao_cands) < 300:
                ao_cands.append({
                    "candidate_id": f"p34-vi-aovqa-{len(ao_cands):04d}",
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
                    "proposed_answer": val,
                    "provenance": "deterministic_candidate_from_ocr",
                    "review_status": "pending_human_review",
                    "human_verified": False,
                })
            if p_idx == 0 and len(gvqa_cands) < 150:
                gvqa_cands.append({
                    "candidate_id": f"p34-vi-gvqa-{len(gvqa_cands):04d}",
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
                    "proposed_answer": val,
                    "proposed_bbox_px": nb,
                    "coord_convention": "pixel_xyxy",
                    "provenance": "deterministic_candidate_from_ocr",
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
        "eligible_vietfintab_ocr_docs": eligible_docs,
        "unique_families_sampled": len(fam_counts),
        "candidates": {
            "vi_ocr": len(ocr_cands),
            "vi_kie": len(kie_cands),
            "vi_vqa_answer_only": len(ao_cands),
            "vi_vqa_grounded": len(gvqa_cands),
        },
        "human_verified": 0,
        "status": "P3_4_ANNOTATION_CANDIDATES_READY_PENDING_HUMAN_REVIEW",
    }
    (OUT_DIR / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))

if __name__ == "__main__":
    main()
