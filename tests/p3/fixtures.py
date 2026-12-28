"""Synthetic fixtures only. No real documents, no network."""
import io
import random
import unicodedata
from pathlib import Path

from PIL import Image, ImageDraw

from scripts.p3.common import image_fingerprint, write_jsonl
from scripts.p3 import schema

VI_TEXTS = ["Tổng doanh thu hoạt động", "Công ty Cổ phần Thử nghiệm", "Số tiền: 1.250.000 đ", "Ngày 05/03/2024"]


def render(seed: int, w=320, h=240) -> bytes:
    rnd = random.Random(seed)
    im = Image.new("RGB", (w, h), (255, 255, 255))
    d = ImageDraw.Draw(im)
    for _ in range(12):
        x0, y0 = rnd.randint(0, w - 60), rnd.randint(0, h - 30)
        d.rectangle([x0, y0, x0 + rnd.randint(20, 55), y0 + rnd.randint(8, 25)], fill=tuple(rnd.randint(0, 200) for _ in range(3)))
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return buf.getvalue()


def make_doc(build: Path, i: int, *, source="SYN", lang="en", domain="receipts_invoices", family=None,
             split="test", seed=None, role="evaluation_candidate", write_image=True) -> dict:
    raw = render(i if seed is None else seed)
    fp = image_fingerprint(raw)
    cid = f"{source.lower()}-{i:05d}"
    rel = f"images/{cid}.png"
    if write_image:
        (build / "images").mkdir(parents=True, exist_ok=True)
        (build / rel).write_bytes(raw)
    fam = family or f"fam-{cid}"
    return {
        "canonical_document_id": cid, "document_family_id": fam, "page_id": f"{cid}-p1",
        "source_dataset": source, "source_revision": "synthetic-1", "original_source_id": f"orig-{i}",
        "upstream_source_id": "UNKNOWN", "original_split": split, "domain": domain, "language": lang,
        "language_verification": "source_stated", "image_path": rel, "image_width": fp["width"],
        "image_height": fp["height"], "file_sha256": fp["file_sha256"], "pixel_sha256": fp["pixel_sha256"],
        "perceptual_hashes": {k: fp[k] for k in ("ahash", "dhash", "phash")},
        "annotation_types": {"ocr_regions": "available", "kie": "unavailable", "vqa": "available"},
        "annotation_provenance": {"ocr_regions": "source_native", "vqa": "source_native"},
        "license_status": "needs_review", "privacy_status": "pending_review", "lineage_status": "unresolved",
        "split_group_id": f"grp-{fam}", "review_status": "unreviewed", "role": role, "origin": "synthetic",
        "inference_authorization": {"authorized": False, "reason": "P3 never authorizes inference"},
    }


def make_ocr(cid: str, w=320, h=240) -> dict:
    regs = []
    for k, t in enumerate(VI_TEXTS):
        t0 = unicodedata.normalize("NFD", t) if k == 0 else t  # NFD original exercises NFC normalization
        regs.append({"text_original": t0, "text_nfc": unicodedata.normalize("NFC", t0),
                     "bbox": [10, 10 + 30 * k, 200, 30 + 30 * k], "language": "vi"})
    return {"canonical_document_id": cid, "regions": regs}


def make_qa(cid: str, n: int, w=320, h=240, qid=None) -> dict:
    bb = [10, 10, 200, 30]
    return {"question_id": qid or f"{cid}-q{n}", "canonical_document_id": cid,
            "question_original": "Tổng doanh thu là bao nhiêu?", "question_language": "vi",
            "answers_original": ["1.250.000"], "answerability": "answerable", "provenance": "source_native",
            "category": "single_region_lookup", "answer_type": "number",
            "evidence": {"status": "available", "regions": [{
                "bbox_px": bb, "bbox_norm": schema.to_bbox_norm(bb, w, h),
                "source_coordinate_space": "pixel", "conversion_provenance": "identity"}]}}


def make_build(tmp: Path, n=4, **kw) -> Path:
    tmp.mkdir(parents=True, exist_ok=True)
    docs = [make_doc(tmp, i, **kw) for i in range(n)]
    write_jsonl(tmp / "documents.jsonl", docs)
    (tmp / "annotations").mkdir(exist_ok=True)
    write_jsonl(tmp / "annotations" / "ocr.jsonl", [make_ocr(d["canonical_document_id"]) for d in docs])
    write_jsonl(tmp / "annotations" / "vqa.jsonl", [make_qa(d["canonical_document_id"], 0) for d in docs])
    return tmp
