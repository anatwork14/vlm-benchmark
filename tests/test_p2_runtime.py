"""P2.1 runtime correctness & regression tests (CPU/mocked, no weights needed)."""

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
    InstrumentationRecord,
    MockVLMAdapter,
    ModelConfig,
    Qwen35Adapter,
    diagnose_prediction,
    parse_grounded_vqa_output,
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
        self.assertTrue(c1.local_files_only)

    def test_matrix_and_pilot_configs_exist(self):
        self.assertEqual(len(list(Path("configs/p2/matrix").glob("*.json"))), 16)
        pilot = json.loads(Path("configs/p2/pilot.json").read_text())
        self.assertEqual(len(pilot["models"]), 4)
        self.assertEqual(len(pilot["task_profiles"]), 4)

    def test_instrumentation_timing_and_evaluator_schema(self):
        inst = InstrumentationRecord(
            image_load_ms=2.0,
            ttft_ms=12.0,
            decode_ms=40.0,
            generate_total_ms=50.0,
            e2e_ms=60.0,
            generated_tokens=5,
            input_sequence_tokens=80,
            visual_placeholder_tokens=64,
            text_tokens=16,
            visual_tokens_pre_merge=256,
            visual_tokens_post_merge=64,
            peak_alloc_mib=1200.5,
        )
        d = inst.finalize()
        self.assertEqual(d["tpot_ms"], 10.0)  # excludes first token: 40 / (5 - 1)
        self.assertEqual(d["generate_total_ms"], 50.0)
        self.assertNotEqual(d["generate_total_ms"], d["decode_ms"])
        self.assertIsNone(d["vision_ms"])
        et = inst.to_evaluator_timing()
        self.assertIsNotNone(et)
        self.assertEqual(et["first_ms"], 12.0)
        self.assertEqual(et["last_ms"], 52.0)
        self.assertEqual(et["tokens"], 5)
        self.assertEqual(et["peak_mib"], 1200.5)
        self.assertEqual(et["visual_tokens"], 64)

    def test_separation_execution_format_correctness_failure(self):
        # Mock returning "mock-output" executes OK but is NOT correct for OCR/VQA!
        d_ocr = diagnose_prediction("ocr", "mock-output", "ok", gt="Xin chào")
        self.assertEqual(d_ocr["execution_status"], "ok")
        self.assertEqual(d_ocr["task_correctness"], "incorrect")
        self.assertEqual(d_ocr["failure_type"], "recognition_error")

        d_ok = diagnose_prediction("ocr", "Xin chào", "ok", gt="Xin chào")
        self.assertEqual(d_ok["task_correctness"], "correct")
        self.assertEqual(d_ok["failure_type"], "none")

        gt_kie = {"header": {"company": "A", "total": "10"}}
        d_bad_json = diagnose_prediction("kie", "{bad", "ok", gt=gt_kie)
        self.assertEqual(d_bad_json["format_status"], "invalid_json")
        self.assertEqual(d_bad_json["failure_type"], "invalid_serialization")

        d_miss = diagnose_prediction("kie", json.dumps({"header": {"company": "A"}}), "ok", gt=gt_kie)
        self.assertEqual(d_miss["format_status"], "valid_json")
        self.assertEqual(d_miss["failure_type"], "missing_field")

        d_ref = diagnose_prediction("vqa", "I cannot read this image.", "ok", gt="42")
        self.assertEqual(d_ref["failure_type"], "refusal")

        d_trunc = diagnose_prediction("ocr", "cut", "ok", gt="cut off", finish_reason="length")
        self.assertEqual(d_trunc["failure_type"], "truncation")

        d_to = diagnose_prediction("ocr", "", "timeout", gt="x")
        self.assertEqual(d_to["execution_status"], "timeout")
        self.assertEqual(d_to["failure_type"], "timeout")

        # Grounded VQA strict parsing
        ans, bbox, fmt = parse_grounded_vqa_output('{"answer":"75","bbox":[10,10,50,40]}', (100, 100))
        self.assertEqual((ans, bbox, fmt), ("75", [10, 10, 50, 40], "valid_grounded_json"))
        d_bbox = diagnose_prediction(
            "vqa", '{"answer":"75","bbox":[70,70,95,95]}', "ok", gt="75", gt_bbox=[10, 10, 50, 40]
        )
        self.assertEqual(d_bbox["failure_type"], "bbox_mismatch")

    def test_incompatible_resume_blocked_before_model_load(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _, rpath, gold_kie = _write_synthetic_dataset(root)
            out_path = root / "preds.jsonl"

            # First run: Qwen3.5-0.8B, profile=False
            a1 = MockVLMAdapter(
                ModelConfig(model_key="qwen3.5-0.8b"),
                responses={"P1": "Xin chào", "P2": json.dumps(gold_kie)},
            )
            s1 = run_experiment(rpath, out_path, a1, profile=False, resume=True)
            self.assertEqual((s1["executed"], s1["skipped_resumed"]), (2, 0))

            # Same config + profile resumes cleanly
            a1_res = MockVLMAdapter(ModelConfig(model_key="qwen3.5-0.8b"))
            s2 = run_experiment(rpath, out_path, a1_res, profile=False, resume=True)
            self.assertEqual((s2["executed"], s2["skipped_resumed"]), (0, 2))

            # Regression: different model (4B) + profile=True MUST fail BEFORE load()
            a2 = MockVLMAdapter(ModelConfig(model_key="qwen3.5-4b"))
            with self.assertRaises(ValueError):
                run_experiment(rpath, out_path, a2, profile=True, resume=True)
            self.assertFalse(a2.loaded)

            # Same model, different profile_mode MUST fail BEFORE load()
            a3 = MockVLMAdapter(ModelConfig(model_key="qwen3.5-0.8b"))
            with self.assertRaises(ValueError):
                run_experiment(rpath, out_path, a3, profile=True, resume=True)
            self.assertFalse(a3.loaded)

    def test_corrupt_duplicate_unknown_checkpoint_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _, rpath, _ = _write_synthetic_dataset(root)
            out_path = root / "preds.jsonl"
            out_path.write_text('{"id":"r1","text":"x","execution_status":"ok","experiment_id":"abc"}\n' * 2)
            a = MockVLMAdapter(ModelConfig(model_key="qwen3.5-0.8b"))
            with self.assertRaises(ValueError):
                run_experiment(rpath, out_path, a, resume=True)
            self.assertFalse(a.loaded)

            out_path.write_text('{"id":"unknown","text":"x","execution_status":"ok","experiment_id":"abc"}\n')
            with self.assertRaises(ValueError):
                run_experiment(rpath, out_path, a, resume=True)

            out_path.write_text('{"broken json\n')
            with self.assertRaises(ValueError):
                run_experiment(rpath, out_path, a, resume=True)

    def test_online_records_unscored_and_e2e_offline_eval(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mpath, rpath, gold_kie = _write_synthetic_dataset(root)
            out_path = root / "preds.jsonl"
            a = MockVLMAdapter(
                ModelConfig(model_key="qwen3.5-0.8b"),
                responses={"P1": "wrong-ocr", "P2": json.dumps(gold_kie)},
            )
            run_experiment(rpath, out_path, a, profile=False)
            rows = [json.loads(l) for l in out_path.read_text().splitlines()]
            self.assertEqual(rows[0]["task_correctness"], "unscored")
            self.assertEqual(rows[0]["failure_type"], "unresolved")
            rep = evaluate(mpath, out_path, "mock")
            self.assertGreater(rep["groups"]["vi/ocr/O"]["scores"]["cer"], 0.0)
            self.assertEqual(rep["groups"]["en/kie/O"]["scores"]["micro_f1"], 1.0)

    def test_authorization_blocks_real_records_via_preflight(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _, rpath, _ = _write_synthetic_dataset(root, origin="real", pii_status="unknown")
            a = MockVLMAdapter(ModelConfig(model_key="qwen3.5-0.8b"))
            with self.assertRaises(ValueError):
                run_experiment(rpath, root / "out.jsonl", a)
            self.assertFalse(a.loaded)

    def test_qwen35_adapter_lazy_init(self):
        a = Qwen35Adapter(ModelConfig(model_key="qwen3.5-0.8b", local_files_only=True))
        self.assertFalse(a.loaded)


if __name__ == "__main__":
    unittest.main()
