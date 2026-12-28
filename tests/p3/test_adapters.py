"""Synthetic-fixture unit tests for the VietFinTab, SROIE, CORD and MMDocBench adapters.

Every raw directory is built inside a temp dir from in-memory PIL images plus tiny JSON / parquet /
TSV files that mimic the pinned layouts. No real data, no network.
"""
from __future__ import annotations

import base64
import csv
import hashlib
import io
import json
import tempfile
import unicodedata
import unittest
from pathlib import Path
from unittest import mock

import pyarrow as pa
import pyarrow.parquet as pq
from PIL import Image, ImageDraw

from scripts.p3 import build as B
from scripts.p3 import schema
from scripts.p3.adapters.cord import CORD
from scripts.p3.adapters.mmdocbench import MMDocBench
from scripts.p3.adapters.sroie import SROIE
from scripts.p3.adapters.vietfintab import VietFinTab
from scripts.p3.common import read_jsonl
from scripts.p3.validate import validate_build

ITEM_KEYS = {"doc", "image_bytes", "image_ext", "ocr", "kie", "qa"}
# base keys every adapter must put in item["doc"] (see scripts/p3/adapters/base.py)
BASE_DOC_KEYS = {"source_dataset", "source_revision", "original_source_id", "upstream_source_id",
                 "original_split", "domain", "language", "language_verification",
                 "document_family_id", "page_label", "diversity_key", "license_status_hint"}


# ---------------------------------------------------------------- helpers

def _img(w, h, fmt="PNG", color=(255, 255, 255)):
    im = Image.new("RGB", (w, h), color)
    ImageDraw.Draw(im).rectangle([5, 5, w // 2, h // 2], fill=(0, 0, 0))
    buf = io.BytesIO()
    im.save(buf, fmt, **({"quality": 90} if fmt == "JPEG" else {}))
    return buf.getvalue()


def _items(adapter_cls, root):
    return list(adapter_cls(Path(root)).items())


def _run_build(adapter_cls, root, out):
    # build() resolves adapters through load_adapter; route it to the class under test
    with mock.patch.object(B, "load_adapter", lambda name, r, limit=None: adapter_cls(r, limit=limit)):
        return B.build([(adapter_cls.name, Path(root))], Path(out), decisions={})


def _fp(items):
    h = hashlib.sha256()
    for it in items:
        h.update(json.dumps({k: it[k] for k in ("doc", "ocr", "kie", "qa")}, sort_keys=True,
                            ensure_ascii=False, default=str).encode("utf8"))
        h.update(it["image_bytes"])
    return h.hexdigest()


def _check_contract(tc, adapter_cls, root):
    """Generic checks shared by all four adapters. Returns the adapter items."""
    items = _items(adapter_cls, root)
    tc.assertTrue(items, "adapter yielded no items")
    for it in items:
        tc.assertTrue(ITEM_KEYS <= set(it), set(it))
        tc.assertTrue(BASE_DOC_KEYS <= set(it["doc"]), BASE_DOC_KEYS - set(it["doc"]))
        tc.assertIn(it["image_ext"], ("png", "jpg"))
        if it["ocr"]:
            for r in it["ocr"]["regions"]:
                # NFC invariant on OCR text
                tc.assertEqual(r["text_nfc"], unicodedata.normalize("NFC", r["text_original"]))
        for q in it["qa"]:
            # adapters only ever emit source_native provenance
            tc.assertEqual(q["provenance"], "source_native")
    # adapter output is deterministic across two runs
    tc.assertEqual(_fp(items), _fp(_items(adapter_cls, root)))

    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        ra = _run_build(adapter_cls, root, t / "a")
        rb = _run_build(adapter_cls, root, t / "b")
        tc.assertEqual(ra["tree_sha256"], rb["tree_sha256"])
        res = validate_build(t / "a", require_isolation=False)
        tc.assertEqual(res["errors"], [], res["errors"])
        docs = read_jsonl(t / "a" / "documents.jsonl")
        tc.assertEqual(len(docs), len(items))
        for d in docs:
            tc.assertTrue(set(schema.REQUIRED_DOC) <= set(d), set(schema.REQUIRED_DOC) - set(d))
            schema.validate_doc(d)
            for k, v in d["annotation_provenance"].items():
                tc.assertEqual(v, "source_native", f"{d['canonical_document_id']} {k}")
            tc.assertFalse(d["inference_authorization"]["authorized"])
        for row in read_jsonl(t / "a" / "annotations" / "ocr.jsonl"):
            for r in row["regions"]:
                tc.assertEqual(r["text_nfc"], unicodedata.normalize("NFC", r["text_original"]))
    return items


# ---------------------------------------------------------------- VietFinTab

def _make_vietfin(root: Path) -> Path:
    (root / "images/ISSUERA").mkdir(parents=True)
    (root / "images/ISSUERB").mkdir(parents=True)
    (root / "contents/ISSUERA").mkdir(parents=True)
    (root / "images/ISSUERA/ISSUERA_CN_2023_1.jpg").write_bytes(_img(200, 100, "JPEG", (250, 250, 250)))
    # image with NO contents json -> must still be yielded, with ocr None
    (root / "images/ISSUERB/ISSUERB_Q1_2023_2.jpg").write_bytes(_img(200, 100, "JPEG", (240, 240, 255)))
    # flat path: must be ignored (only images/<ISSUER>/<id>.jpg is used)
    (root / "images/flat_9_9.jpg").write_bytes(_img(200, 100, "JPEG"))
    ocr = {"ocr": [
        # decomposed (NFD) Vietnamese string exercises NFC normalization
        {"text": unicodedata.normalize("NFD", "Tổng doanh thu"), "bbox": [10, 10, 120, 30]},
        {"text": "Công ty Cổ phần", "bbox": [10, 40, 150, 60]},
    ]}
    (root / "contents/ISSUERA/ISSUERA_CN_2023_1.json").write_text(
        json.dumps(ocr, ensure_ascii=False), encoding="utf8")
    (root / "metadata.jsonl").write_text(
        json.dumps({"id": "ISSUERA_CN_2023_1", "rows": 3}, ensure_ascii=False) + "\n", encoding="utf8")
    return root


class VietFinTabTests(unittest.TestCase):
    def test_contract_and_build(self):
        with tempfile.TemporaryDirectory() as t:
            root = _make_vietfin(Path(t) / "raw")
            _check_contract(self, VietFinTab, root)

    def test_items_content(self):
        with tempfile.TemporaryDirectory() as t:
            root = _make_vietfin(Path(t) / "raw")
            items = {it["doc"]["original_source_id"]: it for it in _items(VietFinTab, root)}
            # flat image ignored; nested ones yielded
            self.assertEqual(set(items), {"ISSUERA/ISSUERA_CN_2023_1", "ISSUERB/ISSUERB_Q1_2023_2"})
            a = items["ISSUERA/ISSUERA_CN_2023_1"]
            self.assertEqual(a["doc"]["upstream_source_id"], "vietfin-report:ISSUERA_CN_2023")
            self.assertEqual(a["doc"]["document_family_id"], "vietfintab:ISSUERA_CN_2023")
            self.assertEqual(a["doc"]["diversity_key"], "vietfintab:ISSUERA")
            self.assertEqual(a["doc"]["meta"], {"id": "ISSUERA_CN_2023_1", "rows": 3})
            self.assertEqual(a["doc"]["domain"], "tables")
            self.assertEqual(a["doc"]["language"], "vi")
            regs = a["ocr"]["regions"]
            self.assertEqual(len(regs), 2)
            # NFD source is preserved in text_original, text_nfc is the composed form
            self.assertNotEqual(regs[0]["text_original"], regs[0]["text_nfc"])
            self.assertEqual(regs[0]["text_nfc"], "Tổng doanh thu")
            self.assertGreaterEqual(regs[0]["vi_diacritic_count"], 1)  # only "ổ" is in VI_CHARS
            self.assertEqual(regs[1]["bbox"], [10, 40, 150, 60])
            self.assertEqual(regs[1]["language"], "vi")
            self.assertEqual(a["qa"], [])
            self.assertIsNone(a["kie"])
            b = items["ISSUERB/ISSUERB_Q1_2023_2"]
            self.assertIsNone(b["ocr"])  # no contents file -> no OCR, not an empty list

    def test_build_marks_missing_ocr_unavailable(self):
        with tempfile.TemporaryDirectory() as t:
            root = _make_vietfin(Path(t) / "raw")
            _run_build(VietFinTab, root, Path(t) / "out")
            docs = {d["original_source_id"]: d for d in read_jsonl(Path(t) / "out" / "documents.jsonl")}
            a = docs["ISSUERA/ISSUERA_CN_2023_1"]
            b = docs["ISSUERB/ISSUERB_Q1_2023_2"]
            self.assertEqual(a["annotation_types"]["ocr_regions"], "available")
            self.assertEqual(b["annotation_types"]["ocr_regions"], "unavailable")
            self.assertEqual(b["annotation_types"]["kie"], "unavailable")
            self.assertEqual(b["annotation_types"]["vqa"], "unavailable")

    def test_limit(self):
        with tempfile.TemporaryDirectory() as t:
            root = _make_vietfin(Path(t) / "raw")
            self.assertEqual(len(list(VietFinTab(root, limit=1).items())), 1)


# ---------------------------------------------------------------- SROIE

def _make_sroie(root: Path) -> Path:
    (root / "data").mkdir(parents=True)
    jpg = _img(200, 300, "JPEG", (245, 245, 235))
    ent_t = pa.struct([(k, pa.string()) for k in ("company", "date", "address", "total")])
    schema_ = pa.schema([
        ("image", pa.struct([("bytes", pa.binary()), ("path", pa.string())])),
        ("key", pa.string()),
        ("image_size", pa.struct([("width", pa.int64()), ("height", pa.int64())])),
        ("entities", ent_t),
        ("words", pa.list_(pa.string())),
        ("bboxes", pa.list_(pa.list_(pa.int64()))),
    ])

    def row(key, words, bboxes, ent):
        return {"image": {"bytes": jpg, "path": key + ".jpg"}, "key": key,
                "image_size": {"width": 200, "height": 300},
                "entities": {k: ent.get(k, "") for k in ("company", "date", "address", "total")},
                "words": words, "bboxes": bboxes}

    train = [
        row("X00016",
            # 5th box is degenerate (x2 == x1), 6th is out of image bounds (y2 > 300): both must be dropped
            ["ACME", "MART", "TOTAL", "12.50", "BAD", "OOB"],
            [[10, 10, 100, 30], [10, 40, 120, 60], [10, 70, 60, 90], [150, 70, 190, 90],
             [5, 5, 5, 50], [150, 250, 190, 400]],
            {"company": "ACME MART", "date": "01/02/2018", "address": "1 Jalan X", "total": "12.50"}),
        row("X00017", ["SHOP"], [[1, 1, 50, 20]], {"company": "SHOP"}),
    ]
    test = [row("X00099", [], [], {"company": "ACME MART", "date": "03/04/2018",
                                  "address": "2 Jalan Y", "total": "9.00"})]
    pq.write_table(pa.Table.from_pylist(train, schema=schema_), root / "data/train-00000-of-00001.parquet")
    pq.write_table(pa.Table.from_pylist(test, schema=schema_), root / "data/test-00000-of-00001.parquet")
    return root


class SROIETests(unittest.TestCase):
    def test_contract_and_build(self):
        with tempfile.TemporaryDirectory() as t:
            root = _make_sroie(Path(t) / "raw")
            _check_contract(self, SROIE, root)

    def test_items_content_and_invalid_bbox_dropped(self):
        with tempfile.TemporaryDirectory() as t:
            root = _make_sroie(Path(t) / "raw")
            items = {it["doc"]["original_source_id"]: it for it in _items(SROIE, root)}
            self.assertEqual(set(items), {"X00016", "X00017", "X00099"})
            a = items["X00016"]
            self.assertEqual(a["doc"]["original_split"], "train")
            self.assertEqual(a["doc"]["license_status_hint"], "needs_review")
            self.assertEqual(a["doc"]["language_verification"], "unverified")
            # degenerate (x2 == x1) and out-of-bounds boxes dropped; the other four kept in order
            self.assertEqual([r["text_original"] for r in a["ocr"]["regions"]],
                             ["ACME", "MART", "TOTAL", "12.50"])
            self.assertEqual([r["bbox"] for r in a["ocr"]["regions"]],
                             [[10, 10, 100, 30], [10, 40, 120, 60], [10, 70, 60, 90], [150, 70, 190, 90]])
            self.assertNotIn("BAD", [r["text_original"] for r in a["ocr"]["regions"]])
            self.assertNotIn("OOB", [r["text_original"] for r in a["ocr"]["regions"]])
            self.assertEqual([f["field_name"] for f in a["kie"]["fields"]], ["company", "date", "address", "total"])
            self.assertEqual(a["kie"]["source_native_schema"], "sroie_header_v1")
            # empty entity fields are not emitted as KIE fields
            b = items["X00017"]
            self.assertEqual([f["field_name"] for f in b["kie"]["fields"]], ["company"])
            self.assertEqual(items["X00099"]["doc"]["original_split"], "test")
            # a record with no words yields no OCR (None, not an empty list)
            self.assertIsNone(items["X00099"]["ocr"])
            self.assertEqual(len(items["X00099"]["kie"]["fields"]), 4)


# ---------------------------------------------------------------- CORD

def _quad(x1, y1, x2, y2):
    return {"x1": x1, "y1": y1, "x2": x2, "y2": y1, "x3": x2, "y3": y2, "x4": x1, "y4": y2}


def _make_cord(root: Path) -> Path:
    (root / "data").mkdir(parents=True)
    png = _img(200, 150, "PNG", (255, 255, 255))

    def gt(image_id, lines):
        return json.dumps({"gt_parse": {"menu": []}, "meta": {"split": "x", "image_id": image_id,
                                                               "image_size": {"width": 200, "height": 150}},
                           "valid_line": lines}, ensure_ascii=False)

    train_lines = [
        {"words": [{"quad": _quad(10, 10, 60, 30), "is_key": 0, "row_id": 0, "text": "MIE"},
                   {"quad": _quad(65, 10, 150, 30), "is_key": 0, "row_id": 0, "text": "GORENG"}],
         "category": "menu.nm", "group_id": 0, "sub_group_id": 0},
        # x from -3 to 230 and y from 50 to 70 on a 200x150 image: must be clamped to [0,200]
        {"words": [{"quad": _quad(-3, 50, 230, 70), "is_key": 0, "row_id": 1, "text": "25000"}],
         "category": "total.total_price", "group_id": 1, "sub_group_id": 0},
    ]
    val_lines = [{"words": [{"quad": _quad(10, 100, 80, 120), "is_key": 0, "row_id": 0, "text": "TOTAL"}],
                  "category": "total.total_price", "group_id": 0, "sub_group_id": 0}]
    rows_train = [{"image": {"bytes": png, "path": "a.png"}, "ground_truth": gt(7, train_lines)}]
    rows_val = [{"image": {"bytes": png, "path": "b.png"}, "ground_truth": gt(9, val_lines)}]
    st = pa.schema([("image", pa.struct([("bytes", pa.binary()), ("path", pa.string())])),
                    ("ground_truth", pa.string())])
    pq.write_table(pa.Table.from_pylist(rows_train, schema=st), root / "data/train-00000-of-00001.parquet")
    pq.write_table(pa.Table.from_pylist(rows_val, schema=st), root / "data/validation-00000-of-00001.parquet")
    return root


class CORDTests(unittest.TestCase):
    def test_contract_and_build(self):
        with tempfile.TemporaryDirectory() as t:
            root = _make_cord(Path(t) / "raw")
            _check_contract(self, CORD, root)

    def test_items_content_and_clamping(self):
        with tempfile.TemporaryDirectory() as t:
            root = _make_cord(Path(t) / "raw")
            items = {it["doc"]["original_source_id"]: it for it in _items(CORD, root)}
            # sample id uses the mapped split name ("val"), not the file prefix
            self.assertEqual(set(items), {"train-00000-7", "val-00000-9"})
            tr = items["train-00000-7"]
            self.assertEqual(tr["doc"]["original_split"], "train")
            self.assertEqual(tr["image_ext"], "png")
            self.assertEqual(tr["doc"]["language"], "other")
            regs = tr["ocr"]["regions"]
            self.assertEqual([r["text_original"] for r in regs], ["MIE", "GORENG", "25000"])
            clamped = regs[2]
            # the quad exceeded the image bounds: clamped to the image and flagged
            self.assertTrue(clamped.get("coord_clamped"))
            self.assertEqual(clamped["bbox"], [0, 50, 200, 70])
            self.assertNotIn("coord_clamped", regs[0])
            for r in regs:
                x1, y1, x2, y2 = r["bbox"]
                self.assertTrue(0 <= x1 < x2 <= 200 and 0 <= y1 < y2 <= 150, r["bbox"])
            fields = tr["kie"]["fields"]
            self.assertEqual([f["field_name"] for f in fields], ["menu.nm", "total.total_price"])
            self.assertEqual(fields[0]["value_original"], "MIE GORENG")
            self.assertEqual(fields[0]["evidence_bbox"], [10, 10, 150, 30])
            self.assertEqual(fields[0]["evidence_status"], "source_native")
            va = items["val-00000-9"]
            self.assertEqual(va["doc"]["original_split"], "val")
            self.assertEqual(va["ocr"]["regions"][0]["bbox"], [10, 100, 80, 120])
            self.assertNotIn("coord_clamped", va["ocr"]["regions"][0])


# ---------------------------------------------------------------- MMDocBench

MM_HEADER = ["index", "image", "raw_question", "question", "answer", "task", "sub_task", "capability"]


def _mm_row(index, png, question, answers, sub_task, capability="text recognition"):
    return {"index": index, "image": base64.b64encode(png).decode("ascii"), "raw_question": question,
            "question": question.lower(), "answer": json.dumps(answers, ensure_ascii=False),
            "task": "QA", "sub_task": sub_task, "capability": capability}


def _write_tsv(path: Path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=MM_HEADER, delimiter="\t")
        w.writeheader()
        w.writerows(rows)


def _make_mmdoc(root: Path) -> Path:
    img_a = _img(400, 200, "PNG", (200, 220, 240))   # DocVQA image shared by two questions
    img_b = _img(400, 200, "PNG", (250, 230, 200))   # DocVQA second image
    img_c = _img(300, 500, "PNG", (230, 250, 230))   # InfographicVQA
    img_d = _img(300, 500, "PNG", (240, 240, 240))   # ChartQA
    d = root / "data_by_task"
    _write_tsv(d / "Document Question Answering.tsv", [
        # two rows, same image -> one canonical item with two QA
        _mm_row("DocVQA_0_0", img_a, "What is the total, in dollars?",
                [{"answer": "1250000", "bbox": [100, 100, 400, 200]}], "DocVQA"),
        _mm_row("DocVQA_0_1", img_a, "Who issued it?",
                [{"answer": "Acme", "bbox": [0, 0, 1000, 1000]},
                 # out-of-range bbox (x2 > 1000): dropped from evidence
                 {"answer": "Beta", "bbox": [1000, 0, 1200, 500]}], "DocVQA"),
        _mm_row("DocVQA_1_0", img_b, "What is the code?",
                [{"answer": "42", "bbox": [500, 500, 600, 600]}], "DocVQA"),
    ])
    _write_tsv(d / "Chart Question Answering.tsv", [
        _mm_row("ChartQA_0_0", img_d, "Is the bar higher?",
                [{"answer": "yes", "bbox": [250, 250, 750, 750]}], "ChartQA", "chart reasoning"),
    ])
    _write_tsv(d / "Infographic Question Answering.tsv", [
        # full-image bbox: rounds to the edge and is clamped to the image
        _mm_row("InfographicVQA_0_0", img_c, "How many sections?",
                [{"answer": "3", "bbox": [1, 1, 999, 999]}], "InfographicVQA"),
    ])
    return root


class MMDocBenchTests(unittest.TestCase):
    def test_contract_and_build(self):
        with tempfile.TemporaryDirectory() as t:
            root = _make_mmdoc(Path(t) / "raw")
            _check_contract(self, MMDocBench, root)

    def test_two_rows_sharing_image_become_one_item(self):
        with tempfile.TemporaryDirectory() as t:
            root = _make_mmdoc(Path(t) / "raw")
            items = _items(MMDocBench, root)
            self.assertEqual(len(items), 4)  # 5 QA rows, 4 distinct (sub_task, image) pages
            shared = [it for it in items if len(it["qa"]) == 2]
            self.assertEqual(len(shared), 1)
            self.assertEqual([q["question_id"] for q in shared[0]["qa"]],
                             ["mmdoc-DocVQA_0_0", "mmdoc-DocVQA_0_1"])
            digests = [hashlib.sha256(it["image_bytes"]).hexdigest() for it in items]
            self.assertEqual(len(set(digests)), 4)

    def test_question_ids_unique_and_bboxes_valid(self):
        with tempfile.TemporaryDirectory() as t:
            root = _make_mmdoc(Path(t) / "raw")
            items = _items(MMDocBench, root)
            qids = [q["question_id"] for it in items for q in it["qa"]]
            self.assertEqual(len(qids), len(set(qids)))
            self.assertEqual(len(qids), 5)
            from io import BytesIO
            for it in items:
                w, h = Image.open(BytesIO(it["image_bytes"])).size
                for q in it["qa"]:
                    schema.validate_qa(dict(q, canonical_document_id="x", category="unclassified",
                                            answer_type="free_text"), w, h)
                    for rg in q["evidence"].get("regions", []):
                        x1, y1, x2, y2 = rg["bbox_px"]
                        self.assertTrue(0 <= x1 < x2 <= w and 0 <= y1 < y2 <= h, rg["bbox_px"])
                        self.assertTrue(all(0.0 <= v <= 1.0 for v in rg["bbox_norm"]), rg["bbox_norm"])

    def test_bbox_conversion_values(self):
        with tempfile.TemporaryDirectory() as t:
            root = _make_mmdoc(Path(t) / "raw")
            qa = {q["question_id"]: q for it in _items(MMDocBench, root) for q in it["qa"]}
            # 0-1000 normalized -> pixels on a 400x200 image
            r = qa["mmdoc-DocVQA_0_0"]["evidence"]["regions"][0]
            self.assertEqual(r["bbox_px"], [40, 20, 160, 40])
            for got, want in zip(r["bbox_norm"], [0.1, 0.1, 0.4, 0.2]):
                self.assertAlmostEqual(got, want)
            self.assertEqual(r["source_coordinate_space"], "normalized_0_1000")
            # invalid second answer bbox dropped; the valid full-image one kept
            ev = qa["mmdoc-DocVQA_0_1"]["evidence"]
            self.assertEqual(ev["status"], "available")
            self.assertEqual([g["bbox_px"] for g in ev["regions"]], [[0, 0, 400, 200]])
            self.assertEqual(qa["mmdoc-DocVQA_0_1"]["answers_original"], ["Acme", "Beta"])
            # ChartQA on 300x500
            self.assertEqual(qa["mmdoc-ChartQA_0_0"]["evidence"]["regions"][0]["bbox_px"], [75, 125, 225, 375])
            # full-image bbox on 300x500 stays inside the image
            self.assertEqual(qa["mmdoc-InfographicVQA_0_0"]["evidence"]["regions"][0]["bbox_px"][2], 300)

    def test_upstream_family_and_domain(self):
        with tempfile.TemporaryDirectory() as t:
            root = _make_mmdoc(Path(t) / "raw")
            by_src = {it["doc"]["original_source_id"].split("_")[0]: it["doc"] for it in _items(MMDocBench, root)}
            self.assertEqual(by_src["DocVQA"]["upstream_family"], "DocVQA")
            self.assertEqual(by_src["InfographicVQA"]["upstream_family"], "DocVQA")
            self.assertNotIn("upstream_family", by_src["ChartQA"])
            self.assertEqual(by_src["DocVQA"]["domain"], "general_documents")
            self.assertEqual(by_src["ChartQA"]["domain"], "charts_infographics")
            with tempfile.TemporaryDirectory() as o:
                _run_build(MMDocBench, root, Path(o) / "out")
                docs = read_jsonl(Path(o) / "out" / "documents.jsonl")
                fams = {d["document_family_id"].split(":")[1].split("_")[0]: d.get("upstream_family") for d in docs}
                self.assertEqual(fams["DocVQA"], "DocVQA")
                self.assertEqual(fams["InfographicVQA"], "DocVQA")
                self.assertIsNone(fams["ChartQA"])
                vqa = read_jsonl(Path(o) / "out" / "annotations" / "vqa.jsonl")
                self.assertEqual(len({q["question_id"] for q in vqa}), 5)


if __name__ == "__main__":
    unittest.main()
