"""Automated contract checks on source-native annotations (P3.3F).

    python -m scripts.p3.annotation_qa <canonical-build>
These checks show that a record is well formed and self-consistent. They do NOT show that an answer is correct:
no item becomes verified here. Items with a hard error are kept out of the pilot."""
from __future__ import annotations

import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

from .common import read_json, read_jsonl, sub, write_json

TOL = 2  # pixels
# Gold known to be wrong for a whole (source, task): never eligible, whatever the per-item checks say.
UNUSABLE = {("SROIE", "ocr"): "HF mirror jsdnrs/ICDAR2019-SROIE: OCR lines cut at the first comma (no comma in any of the "
                              "987 documents); re-acquire from the owner release"}
MOJIBAKE = re.compile("\ufffd|Ã[\x80-\xbf]|á»|áº|Ä‘")


def text_errors(s) -> list[str]:
    if not isinstance(s, str) or not s.strip():
        return ["hard:empty_text"]
    out = []
    if MOJIBAKE.search(s):
        out.append("hard:encoding_damage")
    if any(unicodedata.category(c) == "Cc" and c not in "\n\t\r" for c in s):
        out.append("hard:control_character")
    if unicodedata.normalize("NFC", s) != s:
        out.append("soft:original_not_nfc")
    if s != s.strip():
        out.append("soft:outer_whitespace")
    return out


def box_errors(box, width: int, height: int) -> list[str]:
    if not (isinstance(box, list) and len(box) == 4 and all(isinstance(v, (int, float)) for v in box)):
        return ["hard:box_malformed"]
    x0, y0, x1, y1 = box
    if x1 <= x0 or y1 <= y0:
        return ["hard:box_empty_or_inverted"]
    if x0 < -TOL or y0 < -TOL or x1 > width + TOL or y1 > height + TOL:
        return ["hard:box_outside_image"]
    return []


def ocr_errors(record: dict, doc: dict) -> list[str]:
    out = []
    regions = record.get("regions", [])
    if regions and record.get("coordinate_space") != "pixel_original_image":
        out.append("hard:coordinate_frame_undeclared")
    for g in regions:
        # a region's normalized text must be non-empty and NFC; boxes must lie inside the image
        out += [e for e in text_errors(g.get("text_nfc")) if e.startswith("hard")]
        out += box_errors(g.get("bbox"), doc["image_width"], doc["image_height"])
    return out


def field_errors(field: dict, doc: dict) -> list[str]:
    out = text_errors(field.get("value_original"))
    if not field.get("field_name"):
        out.append("hard:field_unnamed")
    if field.get("evidence_bbox") is not None:
        out += box_errors(field["evidence_bbox"], doc["image_width"], doc["image_height"])
    return out


def qa_errors(q: dict, doc: dict, grounded: bool) -> list[str]:
    out = text_errors(q.get("question_original"))
    answers = q.get("answers_original") or []
    if not answers:
        out.append("hard:no_answer")
    for a in answers:
        out += text_errors(str(a))
    if q.get("answerability") != "answerable":
        out.append("hard:not_answerable")
    if grounded:
        w, h = doc["image_width"], doc["image_height"]
        regions = (q.get("evidence") or {}).get("regions") or []
        if not regions:
            out.append("hard:no_evidence_region")
        for r in regions:
            px, nm = r.get("bbox_px"), r.get("bbox_norm")
            out += box_errors(px, w, h)
            if nm is None or px is None or any(abs(n * s - p) > TOL for n, p, s in zip(nm, px, (w, h, w, h))):
                out.append("hard:pixel_and_normalized_boxes_disagree")
    return out


def hard(errors: list[str]) -> bool:
    return any(e.startswith("hard") for e in errors)


def _plain(s: str) -> str:
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFC", s).casefold())


def main(argv=None):
    build = Path((argv or sys.argv[1:])[0])
    docs = {d["canonical_document_id"]: d for d in read_jsonl(build / "documents.jsonl")}
    overlay = read_json(sub("isolation") / build.name / "lineage_overlay.json")
    cand = {c for c, x in overlay.items() if x["role"] == "evaluation_candidate"}
    stats: dict = defaultdict(Counter)
    ocr_text = defaultdict(str)
    for r in read_jsonl(build / "annotations" / "ocr.jsonl"):
        cid = r["canonical_document_id"]
        if cid in cand and r.get("regions"):
            d, e = docs[cid], ocr_errors(r, docs[cid])
            c = stats[(d["source_dataset"], "ocr")]
            c["items"] += 1
            c["hard_fail"] += hard(e)
            c.update(set(e))
            ocr_text[cid] = _plain(" ".join(g["text_nfc"] for g in r["regions"]))
    for r in read_jsonl(build / "annotations" / "kie.jsonl"):
        cid = r["canonical_document_id"]
        if cid not in cand:
            continue
        d = docs[cid]
        names = Counter(f["field_name"] for f in r["fields"])
        for f in r["fields"]:
            e = field_errors(f, d)
            c = stats[(d["source_dataset"], "kie_field")]
            c["items"] += 1
            c["hard_fail"] += hard(e)
            c.update(set(e))
            c["multi_value_name"] += names[f["field_name"]] > 1
            c["with_evidence_box"] += f.get("evidence_bbox") is not None
            if ocr_text.get(cid) and isinstance(f.get("value_original"), str):
                c["value_checked_against_ocr"] += 1
                c["value_not_found_in_ocr"] += _plain(f["value_original"]) not in ocr_text[cid]
    answers = defaultdict(set)
    for q in read_jsonl(build / "annotations" / "vqa.jsonl"):
        cid = q["canonical_document_id"]
        if cid not in cand or q["provenance"] != "source_native":
            continue
        d = docs[cid]
        grounded = (q.get("evidence") or {}).get("status") == "available"
        e = qa_errors(q, d, grounded)
        c = stats[(d["source_dataset"], "vqa")]
        c["items"] += 1
        c["grounded"] += grounded
        c["hard_fail"] += hard(e)
        c.update(set(e))
        c["multi_region"] += grounded and len(q["evidence"]["regions"]) > 1
        if q.get("answer_type") == "number" and q.get("answers_original"):
            c["number_typed_without_digit"] += not re.search(r"\d", str(q["answers_original"][0]))
        answers[(cid, _plain(q.get("question_original") or ""))].add(tuple(_plain(str(a)) for a in q.get("answers_original") or []))
    conflicts = Counter(docs[cid]["source_dataset"] for (cid, _), v in answers.items() if len(v) > 1)
    report = {"build": build.name, "scope": "source-native annotations of candidate-role records",
              "verified_by_these_checks": 0, "checks": {f"{s}:{k}": dict(v) for (s, k), v in sorted(stats.items())},
              "same_question_conflicting_answers": dict(conflicts)}
    write_json(sub("reports") / f"annotation_qa_{build.name}.json", report)
    print(report["checks"], conflicts)


if __name__ == "__main__":
    main()
