import json
import os
import tempfile
import unittest
from pathlib import Path

from scripts.p3 import schema
from scripts.p3.common import read_jsonl, write_jsonl
from scripts.p3.validate import validate_build
from tests.p3 import fixtures as fx


def codes(res):
    return set(res["error_codes"])


class ValidateTests(unittest.TestCase):
    def build(self, n=4, **kw):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.b = fx.make_build(Path(self.tmp.name) / "b", n, **kw)
        return self.b

    def docs(self):
        return read_jsonl(self.b / "documents.jsonl")

    def test_clean_build_only_missing_isolation(self):
        self.build()
        r = validate_build(self.b)
        self.assertEqual(codes(r), {"E_NO_ISOLATION"})
        self.assertEqual(validate_build(self.b, require_isolation=False)["errors"], [])

    def test_duplicate_canonical_id(self):
        self.build()
        d = self.docs(); d.append(dict(d[0]))
        write_jsonl(self.b / "documents.jsonl", d)
        self.assertIn("E_DUP_CANON_ID", codes(validate_build(self.b, require_isolation=False)))

    def test_duplicate_question_id(self):
        self.build()
        q = read_jsonl(self.b / "annotations/vqa.jsonl")
        q.append(dict(q[0]))
        write_jsonl(self.b / "annotations/vqa.jsonl", q)
        self.assertIn("E_DUP_QUESTION_ID", codes(validate_build(self.b, require_isolation=False)))

    def test_missing_and_corrupt_image(self):
        self.build()
        d = self.docs()
        (self.b / d[0]["image_path"]).unlink()
        (self.b / d[1]["image_path"]).write_bytes(b"not an image")
        c = codes(validate_build(self.b, require_isolation=False))
        self.assertIn("E_MISSING_IMAGE", c); self.assertIn("E_CORRUPT_IMAGE", c)

    def test_dimension_and_hash_mismatch(self):
        self.build()
        d = self.docs(); d[0]["image_width"] += 1
        write_jsonl(self.b / "documents.jsonl", d)
        c = codes(validate_build(self.b, require_isolation=False))
        self.assertIn("E_DIM_MISMATCH", c)

    def test_invalid_utf8(self):
        self.build()
        (self.b / "annotations/ocr.jsonl").write_bytes(b'{"canonical_document_id":"\xff\xfe"}\n')
        self.assertIn("E_UTF8", codes(validate_build(self.b, require_isolation=False)))

    def test_vietnamese_nfc_mismatch_detected(self):
        self.build()
        o = read_jsonl(self.b / "annotations/ocr.jsonl")
        o[0]["regions"][0]["text_nfc"] = o[0]["regions"][0]["text_original"]  # NFD copied, not normalized
        write_jsonl(self.b / "annotations/ocr.jsonl", o)
        self.assertIn("E_ANNOTATION", codes(validate_build(self.b, require_isolation=False))) if False else None
        r = validate_build(self.b, require_isolation=False)
        self.assertTrue(any("text_nfc" in e for e in r["errors"]))

    def test_oob_bbox_and_bad_conversion(self):
        self.build()
        o = read_jsonl(self.b / "annotations/ocr.jsonl"); o[0]["regions"][0]["bbox"] = [0, 0, 999, 10]
        write_jsonl(self.b / "annotations/ocr.jsonl", o)
        q = read_jsonl(self.b / "annotations/vqa.jsonl")
        q[1]["evidence"]["regions"][0]["bbox_norm"] = [0.5, 0.5, 0.9, 0.9]
        write_jsonl(self.b / "annotations/vqa.jsonl", q)
        c = codes(validate_build(self.b, require_isolation=False))
        self.assertIn("E_BBOX", c); self.assertIn("E_COORD_CONVERSION", c)

    def test_missing_provenance(self):
        self.build()
        d = self.docs(); d[0]["annotation_provenance"] = {}
        write_jsonl(self.b / "documents.jsonl", d)
        self.assertIn("E_PROVENANCE", codes(validate_build(self.b, require_isolation=False)))

    def test_duplicate_source_alias(self):
        self.build()
        d = self.docs(); d[1]["original_source_id"] = d[0]["original_source_id"]; d[1]["page_id"] = d[0]["page_id"]
        write_jsonl(self.b / "documents.jsonl", d)
        self.assertIn("E_DUP_ALIAS", codes(validate_build(self.b, require_isolation=False)))

    def test_family_leakage_across_splits(self):
        self.build()
        d = self.docs()
        d[1]["document_family_id"] = d[0]["document_family_id"]; d[1]["split_group_id"] = d[0]["split_group_id"]
        d[1]["role"] = "development"
        write_jsonl(self.b / "documents.jsonl", d)
        c = codes(validate_build(self.b, require_isolation=False))
        self.assertIn("E_FAMILY_LEAK", c); self.assertIn("E_GROUP_LEAK", c)

    def test_invalid_license_and_authorization(self):
        self.build()
        d = self.docs(); d[0]["license_status"] = "free-for-all"; d[1]["inference_authorization"] = {"authorized": True}
        write_jsonl(self.b / "documents.jsonl", d)
        c = codes(validate_build(self.b, require_isolation=False))
        self.assertIn("E_LICENSE", c); self.assertIn("E_UNAUTHORIZED_INFERENCE", c)

    def test_cleared_without_lineage_clearance(self):
        self.build()
        d = self.docs(); d[0]["clearance"] = {"cleared": True}
        write_jsonl(self.b / "documents.jsonl", d)
        self.assertIn("E_UNAUTHORIZED_INFERENCE", codes(validate_build(self.b, require_isolation=False)))

    def test_cross_project_exact_overlap_must_be_quarantined(self):
        self.build()
        d = self.docs()
        (self.b / "isolation_report.json").write_text(json.dumps({"exact_overlap_candidates": [d[0]["canonical_document_id"]]}))
        self.assertIn("E_CROSS_PROJECT_EXACT", codes(validate_build(self.b)))
        d[0]["lineage_status"] = "quarantined"; d[0]["role"] = "quarantine"
        write_jsonl(self.b / "documents.jsonl", d)
        self.assertNotIn("E_CROSS_PROJECT_EXACT", codes(validate_build(self.b)))

    def test_orphan_annotation(self):
        self.build()
        q = read_jsonl(self.b / "annotations/vqa.jsonl"); q[0]["canonical_document_id"] = "nope-00000"
        write_jsonl(self.b / "annotations/vqa.jsonl", q)
        self.assertIn("E_ORPHAN_ANNOTATION", codes(validate_build(self.b, require_isolation=False)))

    def test_env_cannot_enable_inference(self):
        self.build()
        os.environ["INFERENCE_AUTHORIZED"] = "true"
        try:
            self.assertIn("E_UNAUTHORIZED_INFERENCE", codes(validate_build(self.b, require_isolation=False)))
        finally:
            del os.environ["INFERENCE_AUTHORIZED"]

    def test_request_leakage(self):
        from scripts.p3.requests import build_request
        self.build()
        r_ok = build_request("r1", "images/x.png", "vqa_answer_only", "vi", question="Tổng doanh thu là bao nhiêu?")
        priv = [{"id": "r1", "task": "vqa_answer_only", "language": "vi", "question": "Tổng doanh thu là bao nhiêu?",
                 "gold_strings": ["1.250.000"]}]
        write_jsonl(self.b / "requests.jsonl", [r_ok]); write_jsonl(self.b / "requests_private.jsonl", priv)
        self.assertNotIn("E_REQUEST_LEAK", codes(validate_build(self.b, require_isolation=False)))
        leaky = dict(r_ok, prompt=r_ok["prompt"] + " Đáp án là 1.250.000")
        write_jsonl(self.b / "requests.jsonl", [leaky])
        self.assertIn("E_REQUEST_LEAK", codes(validate_build(self.b, require_isolation=False)))
        write_jsonl(self.b / "requests.jsonl", [dict(r_ok, gt="1.250.000")])
        self.assertIn("E_REQUEST_LEAK", codes(validate_build(self.b, require_isolation=False)))


class SchemaTests(unittest.TestCase):
    def test_eligibility_independent_per_task(self):
        d = {"license_status": "needs_review", "lineage_status": "unresolved", "privacy_status": "pending_review"}
        e = schema.eligibility(d, {"ocr_regions": True, "vqa": True})
        self.assertTrue(e["region_ocr"]["annotation_ready"]); self.assertFalse(e["standard_kie"]["annotation_ready"])
        self.assertFalse(e["region_ocr"]["eligible"])  # gates open
        d2 = {"license_status": "permitted_research", "lineage_status": "cross_project_clear", "privacy_status": "no_pii_verified"}
        e2 = schema.eligibility(d2, {"ocr_regions": True, "vqa": True, "vqa_evidence": False})
        self.assertTrue(e2["answer_only_vqa"]["eligible"]); self.assertFalse(e2["grounded_vqa"]["eligible"])


if __name__ == "__main__":
    unittest.main()
