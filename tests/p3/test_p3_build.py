import json, tempfile, unittest
from pathlib import Path

from scripts.p3 import build as B
from scripts.p3.adapters.base import Adapter, ocr_region
from scripts.p3.common import read_jsonl
from scripts.p3.validate import validate_build
from tests.p3 import fixtures as fx


class Syn(Adapter):
    name = "SYN"
    def items(self):
        for i in range(6):
            fam = f"fam{i // 2}"  # pairs share a family
            yield {"doc": {"source_dataset": "SYN", "source_revision": "r1", "original_source_id": f"o{i}",
                           "upstream_source_id": "UNKNOWN", "original_split": "test", "domain": "receipts_invoices",
                           "language": "vi", "language_verification": "source_stated",
                           "document_family_id": fam, "page_label": f"p{i}", "diversity_key": fam},
                   "image_bytes": fx.render(i), "image_ext": "png",
                   "ocr": {"regions": [ocr_region(fx.VI_TEXTS[0], bbox=[1, 1, 50, 20])], "raw": {}},
                   "kie": None, "qa": [] if i % 2 else [{
                       "question_id": f"q{i}", "question_original": "Tổng là bao nhiêu?", "question_language": "vi",
                       "answers_original": ["12"], "answerability": "answerable", "provenance": "source_native"}]}


class BuildTests(unittest.TestCase):
    def run_build(self, d):
        import scripts.p3.build as mod
        mod.load_adapter = lambda name, root, limit=None: Syn(root, limit)
        return mod.build([("SYN", Path("."))], d, decisions={})

    def test_build_validates_and_is_deterministic(self):
        with tempfile.TemporaryDirectory() as t:
            a, b = Path(t) / "a", Path(t) / "b"
            ra, rb = self.run_build(a), self.run_build(b)
            self.assertEqual(ra["tree_sha256"], rb["tree_sha256"])
            self.assertEqual(ra["documents"], 6)
            res = validate_build(a, require_isolation=False)
            self.assertEqual(res["errors"], [], res["errors"])
            docs = read_jsonl(a / "documents.jsonl")
            self.assertEqual(len({d["split_group_id"] for d in docs}), 3)  # families merged
            self.assertTrue(all(d["inference_authorization"]["authorized"] is False for d in docs))
            self.assertTrue(all(d["annotation_types"]["kie"] == "unavailable" for d in docs))
            self.assertEqual(ra["counts"]["cleared_evaluation_samples"], 0)
            self.assertEqual(ra["counts"]["independent_document_families"], 3)

    def test_build_refuses_existing_dir(self):
        with tempfile.TemporaryDirectory() as t:
            self.run_build(Path(t) / "a")
            with self.assertRaises(FileExistsError):
                self.run_build(Path(t) / "a")


if __name__ == "__main__":
    unittest.main()


class IsolationRunTests(unittest.TestCase):
    def test_run_isolation_holds_and_never_clears(self):
        import os, json
        from scripts.p3 import run_isolation
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            b = fx.make_build(t / "b", 4)
            # reference dir containing an exact copy of doc 0 and a recompressed (resized) copy of doc 1
            ref = t / "projects" / "refA"; ref.mkdir(parents=True)
            from PIL import Image
            from scripts.p3.common import read_jsonl as rj
            docs = rj(b / "documents.jsonl")
            (ref / "a.png").write_bytes((b / docs[0]["image_path"]).read_bytes())
            Image.open(b / docs[1]["image_path"]).convert("RGB").resize((200, 150)).save(ref / "b.jpg", quality=70)
            os.makedirs(t / "projects" / "sealed_dir")
            cfg = {"required_references": ["REF", "MISSINGREF"], "sealed_never_opened": ["sealed_dir"],
                   "references": {"REF": {"basis": "test", "dirs": ["refA", "sealed_dir"]},
                                  "MISSINGREF": {"basis": "none", "dirs": []}}}
            (t / "cfg.json").write_text(json.dumps(cfg))
            os.environ["PROJECTS_ROOT"] = str(t / "projects"); os.environ["P3_ROOT"] = str(t / "p3")
            try:
                rep = run_isolation.run(b, config=t / "cfg.json", out=t / "iso")
            finally:
                del os.environ["PROJECTS_ROOT"], os.environ["P3_ROOT"]
            self.assertEqual(rep["cleared_for_transfer_or_confirmation"], 0)
            self.assertIn("MISSINGREF", rep["missing_references"])
            self.assertEqual(rep["status_axes"]["cross_project_independence"], "FAIL_CONFIRMED_OVERLAP_PRESENT")  # never PASS/UNKNOWN-masked; missing refs listed separately
            self.assertEqual(rep["status_axes"]["model_pretraining_contamination"], "UNKNOWN")
            self.assertIn(docs[0]["canonical_document_id"], rep["exact_overlap_candidates"])
            ov = json.loads((t / "iso" / "lineage_overlay.json").read_text())
            self.assertEqual(ov[docs[0]["canonical_document_id"]]["lineage_status"], "quarantined")
            self.assertEqual(ov[docs[0]["canonical_document_id"]]["role"], "quarantine")
            self.assertEqual(ov[docs[2]["canonical_document_id"]]["lineage_status"], "unresolved")
            # derived copy flagged for review (not silently clean)
            self.assertNotEqual(ov[docs[1]["canonical_document_id"]]["lineage_status"], "unresolved")
            res = validate_build(b, isolation_dir=t / "iso")
            self.assertEqual(res["errors"], [], res["errors"])


class ReportTests(unittest.TestCase):
    def test_report_counts_do_not_conflate_and_are_not_cleared(self):
        from scripts.p3 import report
        with tempfile.TemporaryDirectory() as t:
            b = fx.make_build(Path(t) / "b", 4)
            r = report.compute(b, None)
            c = r["counts"]
            self.assertEqual(c["canonical_page_images"], 4)
            self.assertEqual(c["native_qa_pairs"], 4)
            self.assertEqual(c["grounded_qa_pairs"], 4)  # same pairs, not doubled
            self.assertEqual(c["cleared_evaluation_samples"], 0)
            self.assertEqual(r["eligibility"]["answer_only_vqa"]["eligible_after_gates"], 0)
            self.assertEqual(r["eligibility"]["grounded_vqa"]["annotation_ready"], 4)
            self.assertEqual(r["eligibility"]["standard_kie"]["annotation_ready"], 0)
            self.assertFalse(r["inference_authorized"])
            self.assertEqual(r["isolation"], "NOT_RUN")
