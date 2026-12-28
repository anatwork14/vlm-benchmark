"""P1.4 end-to-end integration tests covering actual production code paths.

Uses only cleared synthetic fixtures (pii_status="no_pii_verified", origin="synthetic").
Covers all 15 required scenarios:
  1. Perfect OCR predictions (CER = 0)
  2. Incorrect OCR predictions
  3. Vietnamese diacritic errors
  4. Perfect Standard KIE (header_only: Micro-F1 = Macro-F1 = Doc-EM = 1)
  5. Incorrect KIE
  6. Invalid JSON
  7. Missing fields
  8. Perfect VQA (EM = 1)
  9. Incorrect VQA
 10. Correct answer with incorrect bbox (Joint = 0)
 11. Correct answer with correct bbox (Joint = 1)
 12. Timeout and inference errors
 13. Multiple questions referencing one image
 14. Paired model comparison (including lower-is-better invalid_json_rate & missing_field_rate)
 15. Structural validation rejects unverified records by default
"""

import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from docfaith.compare import compare
from docfaith.demo import write
from docfaith.evaluate import evaluate, validate
from docfaith.inference import run as run_inference


def _make_img(path: Path, color=(240, 240, 240), size=(200, 100)) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", size, color).save(path, format="PNG")


class P14EndToEndTests(unittest.TestCase):
    def _build_fixture(self, root: Path):
        """Build multi-cluster synthetic OCR/KIE/VQA fixture with contained images."""
        _make_img(root / "images" / "d1.png", (250, 250, 250))
        _make_img(root / "images" / "d2.png", (245, 245, 245))

        base = {
            "source": "synthetic-p14",
            "revision": "r1",
            "split": "integration",
            "variant": "O",
            "origin": "synthetic",
            "source_access": "public",
            "pii_status": "no_pii_verified",
        }
        gold_kie = {
            "header": {
                "company": "ACME SDN BHD",
                "address": "1 Main St",
                "date": "12/03/2018",
                "total": "45.00",
            }
        }
        manifest = [
            {
                **base,
                "id": "ocr-1",
                "doc_id": "d1",
                "cluster_id": "c1",
                "template_id": "t1",
                "parent_id": "d1",
                "image": "images/d1.png",
                "task": "ocr",
                "language": "vi",
                "prompt": "Đọc văn bản.",
                "gt": "Doanh thu thuần",
            },
            {
                **base,
                "id": "ocr-2",
                "doc_id": "d2",
                "cluster_id": "c2",
                "template_id": "t2",
                "parent_id": "d2",
                "image": "images/d2.png",
                "task": "ocr",
                "language": "en",
                "prompt": "Read text.",
                "gt": "Total 123.45",
            },
            {
                **base,
                "id": "kie-1",
                "doc_id": "d1",
                "cluster_id": "c1",
                "template_id": "t1",
                "parent_id": "d1",
                "image": "images/d1.png",
                "task": "kie",
                "language": "en",
                "kie_profile": "header_only",
                "prompt": "Extract header JSON.",
                "gt": gold_kie,
            },
            {
                **base,
                "id": "kie-2",
                "doc_id": "d2",
                "cluster_id": "c2",
                "template_id": "t2",
                "parent_id": "d2",
                "image": "images/d2.png",
                "task": "kie",
                "language": "en",
                "kie_profile": "header_only",
                "prompt": "Extract header JSON.",
                "gt": gold_kie,
            },
            # Multiple questions referencing one image (d1)
            {
                **base,
                "id": "vqa-1",
                "doc_id": "d1",
                "cluster_id": "c1",
                "template_id": "t1",
                "parent_id": "d1",
                "question_id": "q1",
                "image": "images/d1.png",
                "task": "vqa",
                "language": "en",
                "prompt": "What is the total?",
                "gt": "45.00",
                "bbox": [10, 10, 60, 40],
            },
            {
                **base,
                "id": "vqa-2",
                "doc_id": "d1",
                "cluster_id": "c1",
                "template_id": "t1",
                "parent_id": "d1",
                "question_id": "q2",
                "image": "images/d1.png",
                "task": "vqa",
                "language": "en",
                "prompt": "What is the year?",
                "gt": "2018",
                "bbox": [70, 10, 120, 40],
            },
        ]
        requests = [
            {k: row[k] for k in ("id", "image", "task", "prompt", "language")}
            for row in manifest
        ]
        mpath = root / "manifest.jsonl"
        rpath = root / "requests.jsonl"
        write(mpath, manifest)
        write(rpath, requests)
        return mpath, rpath, manifest

    def test_full_pipeline_oracle_and_negative_controls(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mpath, rpath, manifest = self._build_fixture(root)

            # Offline oracle predictions constructed from GT
            oracle_map = {
                "ocr-1": {"text": "Doanh thu thuần"},
                "ocr-2": {"text": "Total 123.45"},
                "kie-1": {"text": json.dumps(manifest[2]["gt"])},
                "kie-2": {"text": json.dumps(manifest[3]["gt"])},
                "vqa-1": {"text": "45.00", "bbox": [10, 10, 60, 40]},
                "vqa-2": {"text": "2018", "bbox": [70, 10, 120, 40]},
            }
            # Run through actual label-free inference runner (pixels + prompt only)
            seen_prompts = []

            def oracle_adapter(pixels, prompt):
                seen_prompts.append(prompt)
                idx = len(seen_prompts) - 1
                key = manifest[idx]["id"]
                return oracle_map[key]

            pred_oracle = root / "pred_oracle.jsonl"
            run_inference(rpath, pred_oracle, oracle_adapter)
            rep_oracle = evaluate(mpath, pred_oracle, "oracle")

            # Perfect scores
            self.assertEqual(rep_oracle["groups"]["vi/ocr/O"]["scores"]["cer"], 0.0)
            self.assertEqual(rep_oracle["groups"]["en/ocr/O"]["scores"]["cer"], 0.0)
            kie_s = rep_oracle["groups"]["en/kie/O"]["scores"]
            self.assertEqual(kie_s["micro_f1"], 1.0)
            self.assertEqual(kie_s["macro_f1"], 1.0)
            self.assertEqual(kie_s["doc_em"], 1.0)
            self.assertEqual(kie_s["invalid_json_rate"], 0.0)
            self.assertEqual(kie_s["missing_field_rate"], 0.0)
            vqa_s = rep_oracle["groups"]["en/vqa/O"]["scores"]
            self.assertEqual(vqa_s["em"], 1.0)
            self.assertEqual(vqa_s["joint"], 1.0)

            # Negative controls:
            # - Vietnamese diacritic error on ocr-1
            # - Timeout on ocr-2
            # - Invalid JSON on kie-1
            # - Missing field on kie-2
            # - Correct text + wrong bbox on vqa-1 (Joint=0)
            # - Incorrect answer on vqa-2 (EM=0, Joint=0)
            bad_map = {
                "ocr-1": {"text": "Doanh thu thuan"},
                "ocr-2": {"text": "", "status": "timeout"},
                "kie-1": {"text": "{not valid json"},
                "kie-2": {
                    "text": json.dumps(
                        {
                            "header": {
                                "company": "ACME SDN BHD",
                                "address": "1 Main St",
                                "date": "12/03/2018",
                            }
                        }
                    )
                },
                "vqa-1": {"text": "45.00", "bbox": [120, 60, 190, 95]},
                "vqa-2": {"text": "1999", "bbox": [70, 10, 120, 40]},
            }
            pred_bad = root / "pred_bad.jsonl"
            write(pred_bad, [{"id": k, **v} for k, v in bad_map.items()])
            rep_bad = evaluate(mpath, pred_bad, "negative-ctrl")

            self.assertGreater(rep_bad["groups"]["vi/ocr/O"]["scores"]["cer"], 0.0)
            self.assertGreater(rep_bad["groups"]["vi/ocr/O"]["scores"]["der_all"], 0.0)
            self.assertEqual(rep_bad["groups"]["en/ocr/O"]["completion"], 0.0)
            bad_kie = rep_bad["groups"]["en/kie/O"]["scores"]
            self.assertEqual(bad_kie["invalid_json_rate"], 0.5)
            self.assertEqual(bad_kie["missing_field_rate"], 1.0)  # invalid schema rejects object (8/8)
            self.assertEqual(bad_kie["doc_em"], 0.0)
            bad_vqa = rep_bad["groups"]["en/vqa/O"]["scores"]
            self.assertEqual(bad_vqa["em"], 0.5)
            self.assertEqual(bad_vqa["joint"], 0.0)

            # Paired model comparison: lower-is-better metrics must favor oracle (positive delta)
            cmp_inv = compare(rep_oracle, rep_bad, "en/kie/O", "invalid_json_rate", reps=1000, seed=42)
            self.assertGreater(cmp_inv["delta_favoring_a"], 0.0)
            cmp_miss = compare(rep_oracle, rep_bad, "en/kie/O", "missing_field_rate", reps=1000, seed=42)
            self.assertGreater(cmp_miss["delta_favoring_a"], 0.0)

            # Missing predictions must raise ValueError (cannot silently disappear)
            pred_short = root / "pred_short.jsonl"
            write(pred_short, [{"id": "ocr-1", "text": "Doanh thu thuần"}])
            with self.assertRaises(ValueError):
                evaluate(mpath, pred_short, "short")

    def test_unverified_rejected_by_default_structural_mode_opt_in(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mpath, _, manifest = self._build_fixture(root)
            unverified = [{**row, "pii_status": "unknown"} for row in manifest]
            upath = root / "unverified.jsonl"
            write(upath, unverified)

            with self.assertRaises(ValueError):
                validate(upath)  # default strict mode must fail
            rows = validate(upath, allow_unverified=True)
            self.assertEqual(len(rows), len(manifest))


if __name__ == "__main__":
    unittest.main()
