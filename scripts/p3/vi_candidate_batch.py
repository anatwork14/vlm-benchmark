"""P3.4 Lane B (v3) — Vietnamese candidate annotations from the two-tier table parser.

Every KIE/VQA candidate names its full column path (parent period > leaf header) and
row path (row group > label); anything table_parser cannot name uniquely is skipped.
Candidates are unverified. v3 writes to vi_candidates_p3_5 so the human-reviewed v2
files in vi_candidates_p3_4 are never overwritten.
"""
from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from table_parser import parse_table

BUILD_DIR = Path("private/p3/canonical/p3-b8b76404f1")
OUT_DIR = Path("private/p3/annotations/vi_candidates_p3_5")
# cells a review found to disagree with the image: [[canonical_document_id, value], ...]
BAD_CELLS = Path("private/p3/annotations/vi_candidates_p3_4/review/known_bad_cells.json")
VI_CHARS = re.compile(r"[ăâđêôơưàảãạáằẳẵặắầẩẫậấèẻẽẹéềểễệếìỉĩịíòỏõọóồổỗộốờởỡợớùủũụúừửữựứỳỷỹỵý]", re.I)

def load_jsonl(p: Path):
    with p.open("r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                yield json.loads(line)

def is_vietnamese(labels: list[str]) -> bool:
    """The source tags English-language reports as vi; require diacritics in most row labels."""
    return bool(labels) and sum(bool(VI_CHARS.search(x)) for x in labels) >= 0.5 * len(labels)

def question(row_path: list[str], col_path: list[str]) -> str:
    def part(path):
        text = f'"{path[-1]}"'
        return text + (f' (thuộc nhóm "{" - ".join(path[:-1])}")' if path[:-1] else "")
    return (f"Trong bảng tài chính này, giá trị của mục {part(row_path)} "
            f"tại cột {part(col_path)} là bao nhiêu? Chỉ trả về giá trị.")

def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    bad = {tuple(x) for x in json.loads(BAD_CELLS.read_text())} if BAD_CELLS.exists() else set()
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
        regs = [r for r in regions_by_doc[did] if (r.get("text_nfc") or "").strip() and r.get("bbox")]
        if len(regs) < 6:
            continue
        parsed = parse_table([{"text": r["text_nfc"], "bbox": r["bbox"]} for r in regs])
        facts = [f for f in parsed["facts"] if (did, f["value"]) not in bad]
        if not is_vietnamese([f["row_path"][-1] for f in facts]):
            continue
        eligible_docs += 1
        if fam_counts[fam] >= 3:
            continue
        fam_counts[fam] += 1

        def record(rows, kind, task, **extra):
            rows.append({
                "candidate_id": f"p35-vi-{kind}-{len(rows):04d}",
                "canonical_document_id": did,
                "document_family_id": fam,
                "source_dataset": "VietFinTab",
                "license_status": d.get("license_status"),
                "language": "vi",
                "task": task,
                "image_path": d["image_path"],
                "image_width": d.get("image_width"),
                "image_height": d.get("image_height"),
                **extra,
                "provenance": "deterministic_candidate_v3_two_tier",
                "review_status": "pending_human_review",
                "human_verified": False,
            })

        if len(ocr_cands) < 150:
            record(ocr_cands, "ocr", "ocr", n_regions=len(regs))

        if len(kie_cands) < 150:
            record(kie_cands, "kie", "kie", fields=[{
                "key": f'{" > ".join(f["row_path"])} | {" > ".join(f["col_path"])}',
                "value": f["value"], "row_path": f["row_path"], "col_path": f["col_path"],
                "key_bbox": f["key_bbox"], "value_bbox": f["value_bbox"],
            } for f in facts[:3]])

        for p_idx, f in enumerate(facts[:2]):
            qa = {"question": question(f["row_path"], f["col_path"]),
                  "row_label": " > ".join(f["row_path"]), "col_header": " > ".join(f["col_path"]),
                  "proposed_answer": f["value"]}
            if len(ao_cands) < 300:
                record(ao_cands, "aovqa", "vqa_answer_only", **qa)
            if p_idx == 0 and len(gvqa_cands) < 150:
                record(gvqa_cands, "gvqa", "vqa_grounded", **qa,
                       proposed_bbox_px=f["value_bbox"], coord_convention="pixel_xyxy")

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
        "version": "v3_two_tier",
        "eligible_vietfintab_ocr_docs": eligible_docs,
        "unique_families_sampled": len(fam_counts),
        "candidates": {
            "vi_ocr": len(ocr_cands),
            "vi_kie": len(kie_cands),
            "vi_vqa_answer_only": len(ao_cands),
            "vi_vqa_grounded": len(gvqa_cands),
        },
        "human_verified": 0,
        "status": "P3_4_V3_ANNOTATION_CANDIDATES_READY_PENDING_HUMAN_REVIEW",
    }
    (OUT_DIR / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))

if __name__ == "__main__":
    main()
