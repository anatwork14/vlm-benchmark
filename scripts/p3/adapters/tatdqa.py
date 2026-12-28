"""TAT-DQA (next-tat/TAT-DQA, CC-BY-4.0 per card): financial-report pages with native QA.

* Images: the PNGs shipped in the zips are 224x224 thumbnails and are NOT used. Pages are rendered from the
  shipped PDFs with pypdfium2 at the scale that makes the width equal the OCR page width. A <=1 px height
  difference is handled by scaling OCR coordinates (provenance recorded), never by resampling the image.
* OCR: shipped block-level OCR (text + bbox) is source-native.
* Evidence: ``block_mapping`` gives character spans inside OCR blocks; the evidence box is the union of the
  OCR words overlapping each span (deterministic derivation recorded in conversion_provenance).
* Test answers come from the public ``tatdqa_dataset_test_gold.json`` (public gold => contamination risk).
* Family = source report PDF name (several pages of one report share a family)."""
from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

from .base import Adapter, ocr_region

SPLITS = (("train", "tatdqa_dataset_train.json", "tatdqa_docs_train.zip"),
          ("dev", "tatdqa_dataset_dev.json", "tatdqa_docs_dev.zip"),
          ("test", "tatdqa_dataset_test_gold.json", "tatdqa_docs_test.zip"))
ATYPE = {"span": "extractive_text", "multi-span": "list", "arithmetic": "number", "count": "number"}


def _answers(a):
    if isinstance(a, list):
        return [str(x) for x in a]
    return [str(a)]


def _char_to_words(block, a, b):
    """Union bbox of OCR words overlapping text[a:b] (words are joined by single spaces)."""
    pos, boxes = 0, []
    for w, bb in zip(block["words"]["word_list"], block["words"]["bbox_list"]):
        s, e = pos, pos + len(w)
        if e > a and s < b:
            boxes.append(bb)
        pos = e + 1
    if not boxes:
        return None
    return [min(x[0] for x in boxes), min(x[1] for x in boxes), max(x[2] for x in boxes), max(x[3] for x in boxes)]


class TATDQA(Adapter):
    name = "TAT-DQA"

    def items(self):
        import pypdfium2 as pdfium
        root = Path(self.raw_root)
        n = 0
        for split, dsf, zf in SPLITS:
            zpath = root / zf
            if not zpath.exists():
                continue
            ds = json.loads((root / dsf).read_text(encoding="utf8"))
            with zipfile.ZipFile(zpath) as z:
                for x in sorted(ds, key=lambda e: e["doc"]["uid"]):
                    uid, page, src = x["doc"]["uid"], x["doc"]["page"], x["doc"]["source"]
                    pdf = pdfium.PdfDocument(z.read(f"{split}/{uid}.pdf"))
                    pidx = page - 1 if 0 <= page - 1 < len(pdf) else 0
                    ocr_doc = json.loads(z.read(f"{split}/{uid}.json"))
                    opage = ocr_doc["pages"][pidx] if pidx < len(ocr_doc["pages"]) else ocr_doc["pages"][0]
                    pw, ph = opage["bbox"][2], opage["bbox"][3]
                    pg = pdf[pidx]
                    w_pt, _ = pg.get_size()
                    img = pg.render(scale=pw / w_pt).to_pil().convert("RGB")
                    buf = io.BytesIO()
                    img.save(buf, "PNG")
                    W, H = img.size
                    sx, sy = W / pw, H / ph
                    prov = f"ocr_page={pw}x{ph}; rendered={W}x{H}; px=round(coord*{sx:.6f}|{sy:.6f})"

                    def conv(b):
                        c = [max(0, min(W, round(b[0] * sx))), max(0, min(H, round(b[1] * sy))),
                             max(0, min(W, round(b[2] * sx))), max(0, min(H, round(b[3] * sy)))]
                        return c

                    blocks = {b["uuid"]: b for b in opage["blocks"]}
                    regs = []
                    for b in opage["blocks"]:
                        c = conv(b["bbox"])
                        if c[0] < c[2] and c[1] < c[3] and b["text"].strip():
                            regs.append(ocr_region(b["text"], bbox=c, lang="en", rtype="block"))
                    qas = []
                    for q in x["questions"]:
                        regions = []
                        for bm in q.get("block_mapping", []):
                            for k, (a, b) in bm.items():
                                blk = blocks.get(k)
                                ub = _char_to_words(blk, a, b) if blk else None
                                if ub:
                                    c = conv(ub)
                                    if c[0] < c[2] and c[1] < c[3]:
                                        regions.append({"bbox_px": c, "bbox_norm": [c[0] / W, c[1] / H, c[2] / W, c[3] / H],
                                                        "source_coordinate_space": f"tatdqa_ocr_pixels_{pw}x{ph}",
                                                        "conversion_provenance": prov + "; char-span->overlapping OCR words union"})
                        ev = {"status": "available", "regions": regions} if regions else \
                            {"status": "unavailable", "reason": "no usable block_mapping"}
                        row = {"question_id": "tatdqa-" + q["uid"], "question_original": q["question"], "question_language": "en",
                               "answers_original": _answers(q["answer"]), "answerability": "answerable",
                               "provenance": "source_native", "answer_type": ATYPE.get(q["answer_type"], "free_text"),
                               "answer_scale": q.get("scale", ""), "source_answer_type": q["answer_type"],
                               "source_derivation": q.get("derivation", ""), "evidence": ev}
                        if q["answer_type"] == "arithmetic":
                            row["category"] = "multi_step_reasoning" if q.get("req_comparison") else "arithmetic_reasoning"
                        elif q.get("req_comparison"):
                            row["category"] = "numerical_comparison"
                        qas.append(row)
                    fam = src[:-4] if src.endswith(".pdf") else src
                    yield {"doc": {"source_dataset": "TAT-DQA", "source_revision": root.name, "original_source_id": f"{split}/{uid}",
                                   "upstream_source_id": f"tatdqa-report:{fam}", "original_split": {"dev": "dev"}.get(split, split),
                                   "domain": "financial_documents", "language": "en", "language_verification": "source_stated",
                                   "document_family_id": f"tatdqa:{fam}", "page_label": f"p{page}",
                                   "diversity_key": f"tatdqa-issuer:{fam.rsplit('_', 1)[0]}", "license_status_hint": "permitted_research"},
                           "image_bytes": buf.getvalue(), "image_ext": "png",
                           "ocr": {"regions": regs, "raw": None} if regs else None, "kie": None, "qa": qas}
                    n += 1
                    if self.limit and n >= self.limit:
                        return


ADAPTER = TATDQA
