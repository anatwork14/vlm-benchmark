"""P2.3 tests: task_profile integration, multi-template synthetic dataset, artifacts, notebooks."""

import ast
import json
import tempfile
import unittest
from pathlib import Path

from docfaith.artifacts import write_experiment_artifacts
from docfaith.demo import generate as demo_generate, write
from docfaith.evaluate import evaluate, validate
from docfaith.inference import preflight
from docfaith.synth_p2 import generate_p2_dataset


class P23Tests(unittest.TestCase):
    def test_demo_explicit_task_profiles_oracle_grounded_vqa(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "demo"
            demo_generate(
                root,
                "configs/demo.json",
                "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            )
            rows = validate(root / "manifest.jsonl")
            # Every row carries explicit task_profile
            for r in rows.values():
                self.assertIn(
                    r["task_profile"],
                    {"document_ocr", "kie_standard", "answer_only_vqa"},
                )
            rep = evaluate(root / "manifest.jsonl", root / "oracle.jsonl", "oracle")
            for lang in ("en", "vi"):
                self.assertEqual(rep["groups"][f"{lang}/vqa/O"]["scores"]["em"], 1.0)
                self.assertIsNone(rep["groups"][f"{lang}/vqa/O"]["scores"]["joint"])
                self.assertEqual(rep["quads"][lang]["selective_acc"], 1.0)

    def test_synth_p2_counts_validation_and_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "synth"
            summary = generate_p2_dataset(root, docs_per_template_lang=1)
            self.assertEqual(summary["template_families"], 10)
            self.assertEqual(summary["originals"], 20)
            self.assertEqual(summary["rendered_images"], 80)
            self.assertEqual(summary["requests_per_model"], 320)

            rows = validate(root / "manifest.jsonl")
            reqs = preflight(root / "requests.jsonl")
            self.assertEqual(len(rows), 320)
            self.assertEqual(len(reqs), 320)

            # Produce oracle predictions & verify all 11 artifacts
            preds = []
            for key, r in rows.items():
                if r["task_profile"] == "grounded_vqa":
                    txt = json.dumps({"answer": r["gt"], "bbox": r["bbox"]})
                elif r["task"] == "kie":
                    txt = json.dumps(r["gt"], ensure_ascii=False)
                else:
                    txt = r["gt"]
                preds.append({"id": key, "text": txt})
            ppath = root / "oracle.jsonl"
            write(ppath, preds)

            art_dir = root / "artifacts"
            names = write_experiment_artifacts(
                art_dir,
                root / "manifest.jsonl",
                ppath,
                model_name="oracle",
                experiment_manifest={"test": True},
            )
            self.assertEqual(len(names), 11)
            for fn in names:
                self.assertTrue((art_dir / fn).is_file(), f"missing artifact: {fn}")
            rep = json.loads((art_dir / "aggregate_metrics.json").read_text())
            self.assertEqual(rep["quads"]["vi"]["selective_acc"], 1.0)
            self.assertEqual(rep["quads"]["en"]["selective_acc"], 1.0)

    def test_notebooks_valid_nbformat_and_python_syntax(self):
        for fn in ("notebooks/colab_l4_benchmark.ipynb", "notebooks/kaggle_benchmark.ipynb"):
            nb = json.loads(Path(fn).read_text(encoding="utf8"))
            self.assertEqual(nb["nbformat"], 4)
            code_cells = [c for c in nb["cells"] if c["cell_type"] == "code"]
            self.assertGreaterEqual(len(code_cells), 6)
            for i, cell in enumerate(code_cells):
                src = "".join(cell["source"])
                ast.parse(src, filename=f"{fn}:cell{i}")


if __name__ == "__main__":
    unittest.main()
