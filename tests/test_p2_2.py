"""P2.2 regression tests: Grounded VQA integration, OCR/VQA/KIE decomposition."""

import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from docfaith.demo import write
from docfaith.diagnostics import decompose_kie, decompose_ocr, decompose_vqa
from docfaith.evaluate import evaluate
from docfaith.runtime import parse_grounded_vqa_output


class P22Tests(unittest.TestCase):
    def _score_single_gvqa(self, raw_pred: str, *, gt="75", gt_bbox=None, profile="grounded_vqa"):
        gt_bbox = gt_bbox or [1, 1, 10, 10]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            Image.new("RGB", (100, 100), "white").save(root / "p.png")
            m = [
                {
                    "id": "g1",
                    "image": "p.png",
                    "prompt": "What is A's price?",
                    "task": "vqa",
                    "task_profile": profile,
                    "language": "en",
                    "doc_id": "d1",
                    "cluster_id": "c1",
                    "template_id": "t1",
                    "parent_id": "d1",
                    "variant": "O",
                    "source": "synth",
                    "revision": "r1",
                    "split": "dev",
                    "pii_status": "no_pii_verified",
                    "origin": "synthetic",
                    "source_access": "public",
                    "gt": gt,
                    "bbox": gt_bbox,
                }
            ]
            p = [{"id": "g1", "text": raw_pred}]
            write(root / "m.jsonl", m)
            write(root / "p.jsonl", p)
            rep = evaluate(root / "m.jsonl", root / "p.jsonl", "test")
            return rep["groups"]["en/vqa/O"]["scores"]

    def test_gvqa_all_8_regression_cases(self):
        # 1. Correct JSON and correct bbox -> EM=1, Joint=1
        s1 = self._score_single_gvqa('{"answer":"75","bbox":[1,1,10,10]}')
        self.assertEqual(s1["em"], 1.0)
        self.assertEqual(s1["joint"], 1.0)

        # 2. Correct JSON and incorrect bbox -> EM=1, Joint=0
        s2 = self._score_single_gvqa('{"answer":"75","bbox":[50,50,80,80]}')
        self.assertEqual(s2["em"], 1.0)
        self.assertEqual(s2["joint"], 0.0)

        # 3. Incorrect answer and correct bbox -> EM=0, Joint=0
        s3 = self._score_single_gvqa('{"answer":"82","bbox":[1,1,10,10]}')
        self.assertEqual(s3["em"], 0.0)
        self.assertEqual(s3["joint"], 0.0)

        # 4. Missing bbox -> EM=0, Joint=0 (strict schema)
        s4 = self._score_single_gvqa('{"answer":"75"}')
        self.assertEqual(s4["em"], 0.0)
        self.assertEqual(s4["joint"], 0.0)

        # 5. Invalid coordinates -> out of bounds rejected by strict parser
        s5 = self._score_single_gvqa('{"answer":"75","bbox":[1,1,200,200]}')
        self.assertEqual(s5["em"], 0.0)
        self.assertEqual(s5["joint"], 0.0)

        # 6. Markdown-fenced JSON -> strict parser rejects
        s6 = self._score_single_gvqa('```json\n{"answer":"75","bbox":[1,1,10,10]}\n```')
        self.assertEqual(s6["em"], 0.0)
        self.assertEqual(s6["joint"], 0.0)

        # 7. Truncated JSON -> strict parser rejects
        s7 = self._score_single_gvqa('{"answer":"75","bbox":[1,1,')
        self.assertEqual(s7["em"], 0.0)
        self.assertEqual(s7["joint"], 0.0)

        # 8. Duplicate JSON keys -> strict parser rejects
        _, _, fmt_dup = parse_grounded_vqa_output('{"answer":"75","answer":"82","bbox":[1,1,10,10]}', (100, 100))
        self.assertEqual(fmt_dup, "invalid_grounded_json")

        # Answer-only profile must NOT score grounding
        s_ao = self._score_single_gvqa("75", profile="answer_only_vqa")
        self.assertEqual(s_ao["em"], 1.0)
        self.assertIsNone(s_ao["joint"])

    def test_ocr_vqa_kie_decompositions(self):
        d_en = decompose_ocr("PRICE LIST\nSKU Price\nA 75\nB 75", "PRICE LIST\nSKU Price\nA 75\nB 75\n")
        self.assertAlmostEqual(d_en["strict_cer"], 1 / 30, places=4)
        self.assertEqual(d_en["strict_wer"], 0.0)
        self.assertEqual(d_en["whitespace_normalized_cer"], 0.0)
        self.assertEqual(d_en["category"], "whitespace_only_difference")

        d_vi = decompose_ocr("BẢNG GIÁ\nMã hàng Đơn giá\nA 75\nB 75", "BẢNG GIÁ\n\nMã hàng\tĐơn giá\nA\t75\nB\t75\n")
        self.assertEqual(d_vi["strict_wer"], 0.0)
        self.assertEqual(d_vi["whitespace_normalized_cer"], 0.0)
        self.assertEqual(d_vi["category"], "whitespace_only_difference")

        dv_ws = decompose_vqa("75", "75\n")
        self.assertFalse(dv_ws["strict_em"])
        self.assertTrue(dv_ws["diagnostic_semantic_correct"])
        self.assertEqual(dv_ws["category"], "whitespace_only_difference")

        dv_num = decompose_vqa("75", "750")
        self.assertFalse(dv_num["diagnostic_semantic_correct"])
        self.assertEqual(dv_num["category"], "incorrect_numeric_value")

        gt_kie = {"header": {"title": "PRICE LIST"}, "line_items": [{"sku": "A", "price": "75"}]}
        dk_fence = decompose_kie(gt_kie, '```json\n[{"sku": "A", "price": "75"}]\n```')
        self.assertFalse(dk_fence["strict_parsed"])
        self.assertTrue(dk_fence["markdown_fenced"])
        self.assertTrue(dk_fence["recoverable_json_after_unfencing"])
        self.assertEqual(dk_fence["category"], "markdown_fencing")

        dk_list = decompose_kie(gt_kie, '[{"header_title": "PRICE LIST", "line_items": [{"sku": "A", "price": "75"}]}]')
        self.assertTrue(dk_list["strict_parsed"])
        self.assertTrue(dk_list["all_gt_values_present_in_recovered"])
        self.assertEqual(dk_list["category"], "incorrect_schema_list_instead_of_object")


if __name__ == "__main__":
    unittest.main()
