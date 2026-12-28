"""P2.0 runtime unit & synthetic end-to-end tests (CPU mocked, no weights downloaded)."""

import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from docfaith.demo import write
from docfaith.evaluate import evaluate
from docfaith.runtime import (
    MODEL_REGISTRY,
    TASK_PROFILES,
    AdapterOutput,
    InstrumentationRecord,
    MockVLMAdapter,
    ModelConfig,
    Qwen35Adapter,
    classify_outcome,
    run_experiment,
)


def _write_synthetic_dataset(root: Path, *, origin="synthetic", pii_status="no_pii_verified"):
    img_dir = root / "images"
    img_dir.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (120, 60), (255, 255, 255)).save(img_dir / "a.png")
    Image.new("RGB", (120, 60), (240, 240, 240)).save(img_dir / "b.png")
    gold_kie = {"header": {"company": "ACME", "address": "1 St", "date": "01/01/2025", "total": "10.00"}}
    manifest = [
        {
            "id": "r1",
            "doc_id": "d1",
            "cluster_id": "c1",
            "template_id": "t1",
            "parent_id": "d1",
            "source": "synth-p2",
            "revision": "v1",
            "split": "dev",
            "variant": "O",
            "origin": origin,
            "source_access": "public",
            "pii_status": pii_status,
            "image": "images/a.png",
            "task": "ocr",
            "language": "vi",
            "prompt": "P1",
            "gt": "Xin chào",
        },
        {
            "id": "r2",
            "doc_id": "d2",
            "cluster_id": "c2",
            "template_id": "t2",
            "parent_id": "d2",
            "source": "synth-p2",
            "revision": "v1",
            "split": "dev",
            "variant": "O",
            "origin": origin,
            "source_access": "public",
            "pii_status": pii_status,
            "image": "images/b.png",
            "task": "kie",
            "language": "en",
            "kie_profile": "header_only",
            "prompt": "P2",
            "gt": gold_kie,
        },
    ]
    reqs = [{k: row[k] for k in ("id", "image", "task", "prompt", "language")} for row in manifest]
    write(root / "manifest.jsonl", manifest)
    write(root / "requests.jsonl", reqs)
    return root / "manifest.jsonl", root / "requests.jsonl", gold_kie


class P2RuntimeTests(unittest.TestCase):
    def test_model_registry_and_config_determinism(self):
        self.assertEqual(
            set(MODEL_REGISTRY),
            {"qwen3.5-0.8b", "qwen3.5-2b", "qwen3.5-4b", "qwen3.5-9b"},
        )
        self.assertEqual(len(TASK_PROFILES), 4)
        c1 = ModelConfig(model_key="qwen3.5-0.8b", max_new_tokens=128)
        c2 = ModelConfig(model_key="qwen3.5-0.8b", max_new_tokens=128)
        c3 = ModelConfig(model_key="qwen3.5-4b", max_new_tokens=128)
        self.assertEqual(c1.config_sha256(), c2.config_sha256())
        self.assertNotEqual(c1.config_sha256(), c3.config_sha256())
        self.assertEqual(c1.hf_id, "Qwen/Qwen3.5-0.8B")
        self.assertTrue(c1.local_files_only)

        with self.assertRaises(ValueError):
            ModelConfig(model_key="invalid-model")
        with self.assertRaises(ValueError):
            ModelConfig(model_key="qwen3.5-0.8b", min_pixels=500, max_pixels=100)

    def test_matrix_and_pilot_configs_exist(self):
        matrix = list(Path("configs/p2/matrix").glob("*.json"))
        self.assertEqual(len(matrix), 16)
        pilot = json.loads(Path("configs/p2/pilot.json").read_text())
        self.assertEqual(len(pilot["models"]), 4)
        self.assertEqual(len(pilot["task_profiles"]), 4)

    def test_instrumentation_null_unavailable_and_tokens(self):
        inst = InstrumentationRecord(
            ttft_ms=10.0,
            decode_ms=40.0,
            e2e_ms=50.0,
            generated_tokens=5,
            input_text_tokens=12,
            visual_tokens_pre_merge=64,
            visual_tokens_post_merge=16,
        )
        d = inst.finalize()
        self.assertEqual(d["tpot_ms"], 10.0)
        self.assertEqual(d["throughput_tok_s"], 100.0)
        self.assertIsNone(d["vision_ms"])
        self.assertIsNone(d["peak_alloc_mib"])
        self.assertIsNone(d["peak_reserved_mib"])

    def test_failure_taxonomy_all_modes(self):
        gt_kie = {"header": {"company": "A", "total": "10"}}
        self.assertEqual(classify_outcome("ocr", "hello", "ok", gt="hello"), "ok")
        self.assertEqual(classify_outcome("ocr", "helo", "ok", gt="hello"), "recognition_error")
        self.assertEqual(
            classify_outcome("kie", json.dumps({"header": {"company": "B", "total": "10"}}), "ok", gt=gt_kie),
            "incorrect_value",
        )
        self.assertEqual(classify_outcome("kie", "{bad json", "ok", gt=gt_kie), "invalid_serialization")
        self.assertEqual(
            classify_outcome("kie", json.dumps({"header": {"company": "A"}}), "ok", gt=gt_kie),
            "missing_field",
        )
        self.assertEqual(classify_outcome("vqa", "I cannot read this image.", "ok"), "refusal")
        self.assertEqual(
            classify_outcome("ocr", "cut off", "ok", finish_reason="length"),
            "truncation",
        )
        self.assertEqual(classify_outcome("ocr", "", "timeout"), "timeout")
        self.assertEqual(classify_outcome("ocr", "", "error"), "runtime_error")

    def test_checkpoint_resume_and_synthetic_e2e(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mpath, rpath, gold_kie = _write_synthetic_dataset(root)
            out_path = root / "preds.jsonl"
            cfg = ModelConfig(model_key="qwen3.5-0.8b")
            adapter = MockVLMAdapter(
                cfg,
                responses={
                    "P1": "Xin chào",
                    "P2": json.dumps(gold_kie),
                },
            )
            stats1 = run_experiment(rpath, out_path, adapter, profile=True, resume=True)
            self.assertEqual(stats1, {"total": 2, "executed": 2, "skipped_resumed": 0})
            self.assertEqual(len(adapter.calls), 2)

            # Second run resumes and executes 0 additional requests
            stats2 = run_experiment(rpath, out_path, adapter, profile=True, resume=True)
            self.assertEqual(stats2, {"total": 2, "executed": 0, "skipped_resumed": 2})
            self.assertEqual(len(adapter.calls), 2)

            # Compatible directly with docfaith.evaluate.evaluate
            report = evaluate(mpath, out_path, "mock-qwen3.5-0.8b")
            self.assertEqual(report["groups"]["vi/ocr/O"]["scores"]["cer"], 0.0)
            self.assertEqual(report["groups"]["en/kie/O"]["scores"]["micro_f1"], 1.0)
            self.assertEqual(report["groups"]["en/kie/O"]["scores"]["doc_em"], 1.0)

    def test_authorization_blocks_real_records(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _, rpath, _ = _write_synthetic_dataset(root, origin="real", pii_status="unknown")
            adapter = MockVLMAdapter(ModelConfig(model_key="qwen3.5-0.8b"))
            with self.assertRaises(ValueError):
                run_experiment(rpath, root / "out.jsonl", adapter)
            self.assertFalse(adapter.loaded)

    def test_qwen35_adapter_lazy_init_no_download(self):
        cfg = ModelConfig(model_key="qwen3.5-4b", local_files_only=True)
        adapter = Qwen35Adapter(cfg)
        self.assertFalse(adapter.loaded)
        self.assertEqual(adapter.config.hf_id, "Qwen/Qwen3.5-4B")


if __name__ == "__main__":
    unittest.main()
