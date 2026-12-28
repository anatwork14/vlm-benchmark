"""P2.4 tests: profile-separated eval, grounded VQA, KIE multiset recovery, OCR multilabel, stratified sampling."""

import json
import tempfile
import unittest
from pathlib import Path

from docfaith.demo import write
from docfaith.eval_p2_4 import (
    compare_models_paired,
    evaluate_p2_4,
    stratified_pilot_ids,
)
from docfaith.evaluate import load
from docfaith.synth_p2 import generate_p2_dataset


class P24Tests(unittest.TestCase):
    def test_stratified_pilot_preserves_complete_ostr_families(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "synth"
            generate_p2_dataset(root, docs_per_template_lang=2)
            rows = load(root / "manifest.jsonl")
            ids = stratified_pilot_ids(rows, docs_per_lang=2)
            self.assertEqual(len(ids), 64)
            chosen = [rows[k] for k in ids]
            self.assertEqual({r["language"] for r in chosen}, {"vi", "en"})
            self.assertEqual(
                {r["task_profile"] for r in chosen},
                {"document_ocr", "kie_standard", "answer_only_vqa", "grounded_vqa"},
            )
            self.assertEqual({r["variant"] for r in chosen}, {"O", "S", "T", "R"})
            # Deterministic across repeated calls
            self.assertEqual(ids, stratified_pilot_ids(rows, docs_per_lang=2))

    def test_eval_p2_4_separates_profiles_and_scores_recovery(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "synth"
            generate_p2_dataset(root, docs_per_template_lang=1)
            rows = load(root / "manifest.jsonl")
            preds_ok = []
            preds_bad = []
            for key, r in rows.items():
                tp = r["task_profile"]
                if tp == "grounded_vqa":
                    preds_ok.append({"id": key, "text": json.dumps({"answer": r["gt"], "bbox": r["bbox"]})})
                    preds_bad.append({"id": key, "text": f"```json\n{json.dumps({'answer': r['gt'], 'bbox': r['bbox']})}\n```"})
                elif tp == "kie_standard":
                    preds_ok.append({"id": key, "text": json.dumps(r["gt"], ensure_ascii=False)})
                    preds_bad.append({"id": key, "text": f"```json\n{json.dumps(r['gt'], ensure_ascii=False)}\n```"})
                elif tp == "answer_only_vqa":
                    preds_ok.append({"id": key, "text": r["gt"]})
                    preds_bad.append({"id": key, "text": r["gt"] + "\n"})
                else:
                    preds_ok.append({"id": key, "text": r["gt"]})
                    preds_bad.append({"id": key, "text": r["gt"] + "\n"})
            p1 = root / "p_ok.jsonl"
            p2 = root / "p_bad.jsonl"
            write(p1, preds_ok)
            write(p2, preds_bad)

            ev_ok = evaluate_p2_4(root / "manifest.jsonl", p1, "oracle", dataset_dir=root)
            ev_bad = evaluate_p2_4(root / "manifest.jsonl", p2, "fenced", dataset_dir=root)

            # 2 langs x 4 profiles x 4 variants = 32 cells
            self.assertEqual(len(ev_ok["groups"]), 32)
            self.assertEqual(ev_ok["groups"]["en/grounded_vqa/O"]["joint_accuracy"], 1.0)
            self.assertEqual(ev_ok["groups"]["en/answer_only_vqa/O"]["strict_em"], 1.0)
            self.assertEqual(ev_ok["groups"]["en/kie_standard/O"]["strict_doc_em"], 1.0)
            self.assertEqual(ev_ok["counterfactual"]["vi/grounded_vqa"]["selective_acc"], 1.0)
            self.assertEqual(ev_ok["counterfactual"]["en/answer_only_vqa"]["selective_acc"], 1.0)

            # Fenced JSON fails strict but recovers diagnostically
            self.assertEqual(ev_bad["groups"]["en/kie_standard/O"]["strict_json_validity"], 0.0)
            self.assertEqual(ev_bad["groups"]["en/kie_standard/O"]["diagnostic_json_recoverability"], 1.0)
            self.assertEqual(ev_bad["groups"]["en/kie_standard/O"]["recovered_doc_em"], 1.0)
            self.assertEqual(ev_bad["groups"]["en/kie_standard/O"]["multiset_value_coverage"], 1.0)
            self.assertEqual(ev_bad["groups"]["en/grounded_vqa/O"]["joint_accuracy"], 0.0)
            self.assertEqual(ev_bad["groups"]["en/grounded_vqa/O"]["recovered_joint_accuracy"], 1.0)
            self.assertEqual(ev_bad["groups"]["en/answer_only_vqa/O"]["strict_em"], 0.0)
            self.assertEqual(ev_bad["groups"]["en/answer_only_vqa/O"]["ws_normalized_em"], 1.0)
            self.assertEqual(ev_bad["groups"]["en/document_ocr/O"]["ws_independent_content_error_rate"], 0.0)
            self.assertIn("layout_ws", ev_bad["groups"]["en/document_ocr/O"]["multilabel_categories"])

            # Paired comparison helper
            cmp = compare_models_paired(ev_ok, ev_bad)
            self.assertEqual(cmp["total_paired"], 320)
            self.assertEqual(cmp["by_task_profile"]["answer_only_vqa"]["both_correct"], 80)
            self.assertEqual(cmp["by_task_profile"]["kie_standard"]["a_correct_b_wrong"], 80)


if __name__ == "__main__":
    unittest.main()
