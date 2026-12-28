"""P2.1 VLM capability & diagnostic benchmark runtime.

Key guarantees:
- Immutable experiment identity checked BEFORE adapter.load() on resume
- Unified pre-inference authorization via docfaith.inference.preflight()
- Strict separation: execution_status, format_status, task_correctness, failure_type
- Ground truth ONLY enters offline diagnosis (never exposed to adapters)
- Non-double-counting instrumentation: generate_total_ms != decode_ms;
  real TTFT via token-step timing; TPOT excludes first token; distinct token counts
- Native unmodified BF16 Qwen3.5-0.8B adapter (lazy imports, local_files_only=True)
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field
from pathlib import Path
from time import perf_counter
from typing import Any

from PIL import Image

from . import __version__
from .evaluate import check_box, load, require
from .inference import preflight
from .metrics import nfc, parse

MODEL_REGISTRY: dict[str, dict[str, Any]] = {
    "qwen3.5-0.8b": {
        "hf_id": "Qwen/Qwen3.5-0.8B",
        "architecture": "Qwen3_5ForConditionalGeneration",
        "processor": "AutoProcessor",
        "params_b": 0.8,
    },
    "qwen3.5-2b": {
        "hf_id": "Qwen/Qwen3.5-2B",
        "architecture": "Qwen3_5ForConditionalGeneration",
        "processor": "AutoProcessor",
        "params_b": 2.0,
    },
    "qwen3.5-4b": {
        "hf_id": "Qwen/Qwen3.5-4B",
        "architecture": "Qwen3_5ForConditionalGeneration",
        "processor": "AutoProcessor",
        "params_b": 4.0,
    },
    "qwen3.5-9b": {
        "hf_id": "Qwen/Qwen3.5-9B",
        "architecture": "Qwen3_5ForConditionalGeneration",
        "processor": "AutoProcessor",
        "params_b": 9.0,
    },
}

TASK_PROFILES = ("region_ocr", "kie_standard", "vqa", "grounded_vqa")

REFUSAL_RE = re.compile(
    r"\b(?:i cannot|i can't|unable to (?:read|answer|extract|determine)|"
    r"cannot be determined|not visible|insufficient information|i'?m sorry)\b",
    re.IGNORECASE,
)


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_json(obj: Any) -> str:
    return _sha256_bytes(
        json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf8")
    )


def _safe_pkg_version(name: str) -> str | None:
    try:
        from importlib.metadata import version

        return version(name)
    except Exception:
        return None


def _env_versions() -> dict[str, str | None]:
    return {
        "python": sys.version.split()[0],
        "torch": _safe_pkg_version("torch"),
        "transformers": _safe_pkg_version("transformers"),
        "Pillow": _safe_pkg_version("Pillow"),
    }


@dataclass(frozen=True)
class ModelConfig:
    model_key: str
    revision: str | None = None
    processor_revision: str | None = None
    precision: str = "bf16"
    device: str = "auto"
    attn_implementation: str = "sdpa"
    thinking_mode: bool = False
    min_pixels: int | None = None
    max_pixels: int | None = None
    max_new_tokens: int = 512
    do_sample: bool = False
    temperature: float | None = None
    top_p: float | None = None
    batch_size: int = 1
    seed: int = 42
    local_files_only: bool = True

    def __post_init__(self) -> None:
        if self.model_key not in MODEL_REGISTRY:
            raise ValueError(f"unsupported model_key: {self.model_key}")
        if self.precision not in ("bf16", "fp16", "fp32"):
            raise ValueError(f"unsupported precision: {self.precision}")
        if self.attn_implementation not in ("sdpa", "flash_attention_2", "eager"):
            raise ValueError(f"unsupported attn_implementation: {self.attn_implementation}")
        if self.max_new_tokens <= 0:
            raise ValueError("max_new_tokens must be > 0")
        if self.batch_size <= 0:
            raise ValueError("batch_size must be > 0")
        if self.min_pixels is not None and self.max_pixels is not None:
            if self.min_pixels > self.max_pixels:
                raise ValueError("min_pixels must be <= max_pixels")

    @property
    def hf_id(self) -> str:
        return MODEL_REGISTRY[self.model_key]["hf_id"]

    def to_dict(self) -> dict[str, Any]:
        return {**asdict(self), "hf_id": self.hf_id}

    def config_sha256(self) -> str:
        return _sha256_json(self.to_dict())


def compute_experiment_identity(
    config: ModelConfig,
    requests_path: Path,
    *,
    profile: bool,
    resolved_model_revision: str | None = None,
    resolved_processor_revision: str | None = None,
) -> dict[str, Any]:
    """Compute immutable identity covering model, dataset, images, decoding, profile, env."""
    root = requests_path.resolve().parent
    manifest_path = root / "manifest.jsonl"
    manifest_sha = _sha256_bytes(manifest_path.read_bytes())
    requests_sha = _sha256_bytes(requests_path.read_bytes())

    records = load(requests_path)
    img_digests: dict[str, str] = {}
    prompt_items = []
    for key in sorted(records):
        req = records[key]
        img_rel = req["image"]
        if img_rel not in img_digests:
            img_path = (root / img_rel).resolve()
            require(img_path.is_relative_to(root) and img_path.is_file(), "invalid image path")
            img_digests[img_rel] = _sha256_bytes(img_path.read_bytes())
        prompt_items.append((key, req["task"], req["language"], req["prompt"]))

    payload = {
        "model_key": config.model_key,
        "hf_id": config.hf_id,
        "resolved_model_revision": resolved_model_revision or config.revision,
        "resolved_processor_revision": resolved_processor_revision or config.processor_revision,
        "manifest_sha256": manifest_sha,
        "images_sha256": _sha256_json(img_digests),
        "requests_sha256": requests_sha,
        "prompt_config_sha256": _sha256_json(prompt_items),
        "decoding": {
            "max_new_tokens": config.max_new_tokens,
            "do_sample": config.do_sample,
            "temperature": config.temperature,
            "top_p": config.top_p,
            "thinking_mode": config.thinking_mode,
            "min_pixels": config.min_pixels,
            "max_pixels": config.max_pixels,
            "batch_size": config.batch_size,
            "seed": config.seed,
        },
        "precision": config.precision,
        "attn_implementation": config.attn_implementation,
        "profile_mode": bool(profile),
        "runtime_version": __version__,
        "environment": _env_versions(),
    }
    return {**payload, "experiment_id": _sha256_json(payload)}


@dataclass
class InstrumentationRecord:
    """Non-double-counting component timings (ms), memory (MiB), and token counts.

    Every unavailable measurement remains None (serialized as JSON null).
    """

    image_load_ms: float | None = None
    preprocess_ms: float | None = None
    h2d_ms: float | None = None
    vision_ms: float | None = None
    merge_ms: float | None = None
    prefill_ms: float | None = None
    first_token_ms: float | None = None
    decode_ms: float | None = None  # Post-first-token autoregressive decode ONLY
    generate_total_ms: float | None = None  # Entire model.generate() call
    parse_ms: float | None = None
    ttft_ms: float | None = None  # Actual first-token emission relative to request start
    tpot_ms: float | None = None  # Excludes first token
    e2e_ms: float | None = None  # Includes image_load_ms
    peak_alloc_mib: float | None = None
    peak_reserved_mib: float | None = None
    input_sequence_tokens: int | None = None
    text_tokens: int | None = None
    visual_placeholder_tokens: int | None = None
    visual_tokens_pre_merge: int | None = None
    visual_tokens_post_merge: int | None = None
    generated_tokens: int | None = None
    throughput_tok_s: float | None = None
    profile_mode: bool = False

    def finalize(self) -> dict[str, Any]:
        # TPOT strictly excludes first-token generation.
        if (
            self.tpot_ms is None
            and self.decode_ms is not None
            and self.generated_tokens is not None
            and self.generated_tokens > 1
        ):
            self.tpot_ms = self.decode_ms / (self.generated_tokens - 1)
        if (
            self.throughput_tok_s is None
            and self.generated_tokens is not None
            and self.e2e_ms is not None
            and self.e2e_ms > 0
        ):
            self.throughput_tok_s = round(self.generated_tokens / (self.e2e_ms / 1000.0), 4)
        return asdict(self)

    def to_evaluator_timing(self) -> dict[str, Any] | None:
        """Convert to docfaith.evaluate.timing() schema when all 4 required keys exist."""
        if (
            self.ttft_ms is None
            or self.e2e_ms is None
            or self.generated_tokens is None
            or self.generated_tokens <= 0
        ):
            return None
        last_ms = self.ttft_ms + (self.decode_ms or 0.0)
        if last_ms < self.ttft_ms:
            last_ms = self.ttft_ms
        e2e = max(self.e2e_ms, last_ms)
        d: dict[str, Any] = {
            "first_ms": float(self.ttft_ms),
            "last_ms": float(last_ms),
            "e2e_ms": float(e2e),
            "tokens": int(self.generated_tokens),
        }
        if self.peak_alloc_mib is not None:
            d["peak_mib"] = float(self.peak_alloc_mib)
        for src, dst in (
            ("vision_ms", "vision_ms"),
            ("merge_ms", "merge_ms"),
            ("prefill_ms", "prefill_ms"),
            ("decode_ms", "decode_ms"),
            ("visual_tokens_post_merge", "visual_tokens"),
        ):
            val = getattr(self, src)
            if val is not None:
                d[dst] = val
        return d


class StageTimer:
    """Monotonic timer for non-nested stages with optional CUDA synchronization."""

    def __init__(self, use_cuda: bool = False) -> None:
        self.use_cuda = use_cuda
        self._start: float | None = None
        self._torch: Any = None
        self.elapsed_ms = 0.0
        if use_cuda:
            import torch

            self._torch = torch

    def __enter__(self) -> "StageTimer":
        if self.use_cuda and self._torch is not None:
            self._torch.cuda.synchronize()
        self._start = perf_counter()
        return self

    def __exit__(self, *_: object) -> None:
        if self.use_cuda and self._torch is not None:
            self._torch.cuda.synchronize()
        self.elapsed_ms = 1000.0 * (perf_counter() - (self._start or perf_counter()))


@dataclass
class AdapterOutput:
    raw_text: str
    execution_status: str = "ok"
    bbox: list[float] | None = None
    finish_reason: str | None = None
    error: str | None = None
    instrumentation: InstrumentationRecord = field(default_factory=InstrumentationRecord)


def parse_grounded_vqa_output(
    raw_text: str, image_size: tuple[int, int] | None = None
) -> tuple[str | None, list[float] | None, str]:
    """Strictly parse JSON {"answer": str, "bbox": [x1,y1,x2,y2]} without repairing raw_text."""
    try:
        obj = parse(raw_text)
    except ValueError:
        return None, None, "invalid_grounded_json"
    if not isinstance(obj, dict) or set(obj.keys()) != {"answer", "bbox"}:
        return None, None, "invalid_grounded_json"
    ans, bbox = obj.get("answer"), obj.get("bbox")
    if not isinstance(ans, str) or not ans:
        return None, None, "invalid_grounded_json"
    if image_size is not None:
        if not check_box(bbox, *image_size):
            return ans, None, "invalid_grounded_bbox"
    elif not (isinstance(bbox, list) and len(bbox) == 4):
        return ans, None, "invalid_grounded_json"
    return ans, bbox, "valid_grounded_json"


def check_format_online(task: str, raw_text: str, *, grounded: bool = False) -> str:
    """Syntax-only format check (NO ground truth accessed)."""
    if task == "kie":
        try:
            obj = parse(raw_text)
        except ValueError:
            return "invalid_json"
        if isinstance(obj, dict) and isinstance(obj.get("header"), dict):
            return "valid_json"
        return "invalid_json"
    if task == "vqa" and grounded:
        _, _, fmt = parse_grounded_vqa_output(raw_text)
        return fmt
    return "not_checked"


def diagnose_prediction(
    task: str,
    raw_text: str,
    execution_status: str,
    *,
    gt: Any,
    gt_bbox: list[float] | None = None,
    pred_bbox: list[float] | None = None,
    finish_reason: str | None = None,
    generated_tokens: int | None = None,
    max_new_tokens: int | None = None,
) -> dict[str, str]:
    """Offline diagnostic classification separating execution, format, correctness, failure.

    Never called with ground truth inside adapters or online inference.
    """
    grounded = task == "vqa" and gt_bbox is not None
    fmt = check_format_online(task, raw_text, grounded=grounded)

    if execution_status == "timeout":
        return {
            "execution_status": "timeout",
            "format_status": fmt,
            "task_correctness": "incorrect",
            "failure_type": "timeout",
        }
    if execution_status == "error":
        return {
            "execution_status": "error",
            "format_status": fmt,
            "task_correctness": "incorrect",
            "failure_type": "runtime_error",
        }
    if finish_reason == "length" or (
        generated_tokens is not None
        and max_new_tokens is not None
        and generated_tokens >= max_new_tokens
    ):
        return {
            "execution_status": "ok",
            "format_status": fmt,
            "task_correctness": "incorrect",
            "failure_type": "truncation",
        }
    if raw_text and REFUSAL_RE.search(raw_text):
        return {
            "execution_status": "ok",
            "format_status": fmt,
            "task_correctness": "incorrect",
            "failure_type": "refusal",
        }

    if task == "kie":
        if fmt != "valid_json":
            return {
                "execution_status": "ok",
                "format_status": fmt,
                "task_correctness": "incorrect",
                "failure_type": "invalid_serialization",
            }
        obj = parse(raw_text)
        req_keys = set(gt["header"].keys()) if isinstance(gt, dict) and "header" in gt else set()
        if not req_keys.issubset(obj["header"].keys()) or any(
            obj["header"].get(k) in (None, "") for k in req_keys
        ):
            return {
                "execution_status": "ok",
                "format_status": fmt,
                "task_correctness": "incorrect",
                "failure_type": "missing_field",
            }
        if obj["header"] == gt["header"]:
            return {
                "execution_status": "ok",
                "format_status": fmt,
                "task_correctness": "correct",
                "failure_type": "none",
            }
        return {
            "execution_status": "ok",
            "format_status": fmt,
            "task_correctness": "incorrect",
            "failure_type": "incorrect_value",
        }

    if task == "vqa":
        ans_text = raw_text
        bbox_used = pred_bbox
        if grounded:
            if fmt != "valid_grounded_json":
                return {
                    "execution_status": "ok",
                    "format_status": fmt,
                    "task_correctness": "incorrect",
                    "failure_type": "invalid_serialization",
                }
            ans_text, bbox_used, _ = parse_grounded_vqa_output(raw_text)
        text_ok = nfc(ans_text or "") == nfc(gt)
        if not text_ok:
            return {
                "execution_status": "ok",
                "format_status": fmt,
                "task_correctness": "incorrect",
                "failure_type": "incorrect_value",
            }
        if grounded:
            from .metrics import iou

            if iou(gt_bbox, bbox_used) < 0.5:
                return {
                    "execution_status": "ok",
                    "format_status": fmt,
                    "task_correctness": "incorrect",
                    "failure_type": "bbox_mismatch",
                }
        return {
            "execution_status": "ok",
            "format_status": fmt,
            "task_correctness": "correct",
            "failure_type": "none",
        }

    # OCR
    if nfc(raw_text) == nfc(gt):
        return {
            "execution_status": "ok",
            "format_status": fmt,
            "task_correctness": "correct",
            "failure_type": "none",
        }
    return {
        "execution_status": "ok",
        "format_status": fmt,
        "task_correctness": "incorrect",
        "failure_type": "recognition_error",
    }


class BaseVLMAdapter(ABC):
    """Abstract native, unmodified VLM inference adapter."""

    def __init__(self, config: ModelConfig) -> None:
        self.config = config
        self.loaded = False
        self.resolved_model_revision: str | None = config.revision
        self.resolved_processor_revision: str | None = config.processor_revision

    @abstractmethod
    def load(self) -> None:
        """Load model and processor once."""

    @abstractmethod
    def predict(
        self, image: Image.Image, prompt: str, *, profile: bool = False
    ) -> AdapterOutput:
        """Run inference on RGB pixels and prompt only (NO ground truth)."""


class MockVLMAdapter(BaseVLMAdapter):
    """Deterministic CPU mock adapter for runtime tests without weights."""

    def __init__(
        self,
        config: ModelConfig,
        responses: dict[str, AdapterOutput | str] | None = None,
        default_text: str = "mock-output",
    ) -> None:
        super().__init__(config)
        self.responses = responses or {}
        self.default_text = default_text
        self.calls: list[tuple[tuple[int, int], str, bool]] = []

    def load(self) -> None:
        self.loaded = True

    def predict(
        self, image: Image.Image, prompt: str, *, profile: bool = False
    ) -> AdapterOutput:
        require(self.loaded, "adapter not loaded")
        self.calls.append((image.size, prompt, profile))
        t0 = perf_counter()
        resp = self.responses.get(prompt, self.default_text)
        if isinstance(resp, str):
            out = AdapterOutput(raw_text=resp)
        else:
            out = AdapterOutput(
                raw_text=resp.raw_text,
                execution_status=resp.execution_status,
                bbox=resp.bbox,
                finish_reason=resp.finish_reason,
                error=resp.error,
            )
        inst = out.instrumentation
        inst.profile_mode = profile
        inst.input_sequence_tokens = max(1, len(prompt.split()))
        inst.text_tokens = inst.input_sequence_tokens
        inst.visual_placeholder_tokens = 0
        inst.generated_tokens = len(out.raw_text.split()) if out.raw_text else 0
        inst.generate_total_ms = 1000.0 * (perf_counter() - t0)
        return out


class Qwen35Adapter(BaseVLMAdapter):
    """Native unmodified Qwen3.5 VLM adapter (lazy imports, local_files_only=True)."""

    def __init__(self, config: ModelConfig) -> None:
        super().__init__(config)
        self._model: Any = None
        self._processor: Any = None
        self._torch: Any = None

    def load(self) -> None:
        import torch
        from transformers import AutoModelForImageTextToText, AutoProcessor

        self._torch = torch
        dtype_map = {
            "bf16": torch.bfloat16,
            "fp16": torch.float16,
            "fp32": torch.float32,
        }
        kwargs: dict[str, Any] = {
            "local_files_only": self.config.local_files_only,
            "torch_dtype": dtype_map[self.config.precision],
            "attn_implementation": self.config.attn_implementation,
        }
        if self.config.revision:
            kwargs["revision"] = self.config.revision
        if self.config.device == "auto":
            kwargs["device_map"] = "auto"

        proc_kwargs: dict[str, Any] = {"local_files_only": self.config.local_files_only}
        if self.config.processor_revision or self.config.revision:
            proc_kwargs["revision"] = self.config.processor_revision or self.config.revision
        if self.config.min_pixels is not None:
            proc_kwargs["min_pixels"] = self.config.min_pixels
        if self.config.max_pixels is not None:
            proc_kwargs["max_pixels"] = self.config.max_pixels

        self._processor = AutoProcessor.from_pretrained(self.config.hf_id, **proc_kwargs)
        self._model = AutoModelForImageTextToText.from_pretrained(self.config.hf_id, **kwargs)
        if self.config.device != "auto":
            self._model.to(self.config.device)
        self._model.eval()
        self.resolved_model_revision = getattr(self._model.config, "_commit_hash", self.config.revision)
        self.loaded = True

    def predict(
        self, image: Image.Image, prompt: str, *, profile: bool = False
    ) -> AdapterOutput:
        require(self.loaded, "adapter not loaded")
        torch = self._torch
        use_cuda = torch.cuda.is_available() and str(self._model.device).startswith("cuda")
        inst = InstrumentationRecord(profile_mode=profile)
        t_all = perf_counter()

        if use_cuda:
            torch.cuda.reset_peak_memory_stats()

        messages = [
            {
                "role": "user",
                "content": [
                    {"type": "image", "image": image},
                    {"type": "text", "text": prompt},
                ],
            }
        ]
        with StageTimer(use_cuda=False) as t_prep:
            try:
                text_in = self._processor.apply_chat_template(
                    messages,
                    tokenize=False,
                    add_generation_prompt=True,
                    enable_thinking=self.config.thinking_mode,
                )
            except TypeError:
                text_in = self._processor.apply_chat_template(
                    messages,
                    tokenize=False,
                    add_generation_prompt=True,
                )
            inputs = self._processor(text=[text_in], images=[image], return_tensors="pt")
        inst.preprocess_ms = t_prep.elapsed_ms

        with StageTimer(use_cuda=use_cuda) as t_h2d:
            inputs = {k: v.to(self._model.device) for k, v in inputs.items()}
        inst.h2d_ms = t_h2d.elapsed_ms

        if "input_ids" in inputs:
            ids = inputs["input_ids"]
            seq_len = int(ids.shape[-1])
            inst.input_sequence_tokens = seq_len
            img_tok_id = getattr(self._model.config, "image_token_id", None)
            if img_tok_id is not None:
                vis_ph = int((ids == img_tok_id).sum().item())
                inst.visual_placeholder_tokens = vis_ph
                inst.text_tokens = seq_len - vis_ph
        if "image_grid_thw" in inputs:
            thw = inputs["image_grid_thw"]
            pre = int((thw[:, 0] * thw[:, 1] * thw[:, 2]).sum().item())
            inst.visual_tokens_pre_merge = pre
            merge_size = getattr(getattr(self._processor, "image_processor", None), "merge_size", None)
            if merge_size:
                inst.visual_tokens_post_merge = pre // (int(merge_size) ** 2)

        gen_kwargs: dict[str, Any] = {
            "max_new_tokens": self.config.max_new_tokens,
            "do_sample": self.config.do_sample,
        }
        if self.config.do_sample:
            torch.manual_seed(self.config.seed)
            if use_cuda:
                torch.cuda.manual_seed_all(self.config.seed)
            if self.config.temperature is not None:
                gen_kwargs["temperature"] = self.config.temperature
            if self.config.top_p is not None:
                gen_kwargs["top_p"] = self.config.top_p

        # Optional non-nested stage hooks only during profile=True.
        handles: list[Any] = []
        hook_times: dict[str, float] = {}
        first_token_ts: list[float] = []

        if profile:
            visual = getattr(getattr(self._model, "model", self._model), "visual", None)
            merger = getattr(visual, "merger", None) if visual is not None else None
            if visual is not None:
                t_v: dict[str, float] = {}

                def _v_pre(_m, _a):
                    if use_cuda:
                        torch.cuda.synchronize()
                    t_v["s"] = perf_counter()

                def _v_post(_m, _a, _o):
                    if use_cuda:
                        torch.cuda.synchronize()
                    hook_times["vision_total_ms"] = 1000.0 * (perf_counter() - t_v["s"])

                handles.append(visual.register_forward_pre_hook(_v_pre))
                handles.append(visual.register_forward_hook(_v_post))
            if merger is not None:
                t_m: dict[str, float] = {}

                def _m_pre(_m, _a):
                    if use_cuda:
                        torch.cuda.synchronize()
                    t_m["s"] = perf_counter()

                def _m_post(_m, _a, _o):
                    if use_cuda:
                        torch.cuda.synchronize()
                    hook_times["merge_ms"] = 1000.0 * (perf_counter() - t_m["s"])

                handles.append(merger.register_forward_pre_hook(_m_pre))
                handles.append(merger.register_forward_hook(_m_post))

        # Capture actual first-token emission timestamp via StoppingCriteria.
        from transformers import StoppingCriteria, StoppingCriteriaList

        class _FirstTokenTimer(StoppingCriteria):
            def __call__(self, input_ids, scores, **kwargs):
                if not first_token_ts:
                    if use_cuda:
                        torch.cuda.synchronize()
                    first_token_ts.append(perf_counter())
                return False

        gen_kwargs["stopping_criteria"] = StoppingCriteriaList([_FirstTokenTimer()])

        t_gen_end = None
        try:
            with StageTimer(use_cuda=use_cuda) as t_gen:
                with torch.inference_mode():
                    out_ids = self._model.generate(**inputs, **gen_kwargs)
            if use_cuda:
                torch.cuda.synchronize()
            t_gen_end = perf_counter()
            inst.generate_total_ms = t_gen.elapsed_ms
        finally:
            for h in handles:
                h.remove()

        if profile and "vision_total_ms" in hook_times:
            merge_ms = hook_times.get("merge_ms")
            if merge_ms is not None:
                inst.merge_ms = merge_ms
                inst.vision_ms = max(0.0, hook_times["vision_total_ms"] - merge_ms)
            else:
                inst.vision_ms = hook_times["vision_total_ms"]

        if first_token_ts and t_gen_end is not None:
            t_ft = first_token_ts[0]
            inst.ttft_ms = 1000.0 * (t_ft - t_all)
            inst.decode_ms = max(0.0, 1000.0 * (t_gen_end - t_ft))

        with StageTimer(use_cuda=False) as t_parse:
            in_len = inputs["input_ids"].shape[-1]
            new_tokens = out_ids[0, in_len:]
            inst.generated_tokens = int(new_tokens.shape[0])
            raw_text = self._processor.decode(new_tokens, skip_special_tokens=True)
        inst.parse_ms = t_parse.elapsed_ms

        if use_cuda:
            inst.peak_alloc_mib = round(torch.cuda.max_memory_allocated() / (1024 ** 2), 2)
            inst.peak_reserved_mib = round(torch.cuda.max_memory_reserved() / (1024 ** 2), 2)

        inst.e2e_ms = 1000.0 * (perf_counter() - t_all)
        finish_reason = "length" if inst.generated_tokens >= self.config.max_new_tokens else "stop"
        return AdapterOutput(
            raw_text=raw_text,
            execution_status="ok",
            finish_reason=finish_reason,
            instrumentation=inst,
        )


def _validate_existing_checkpoint(
    output_path: Path, expected_experiment_id: str, valid_ids: set[str]
) -> set[str]:
    """Validate checkpoint integrity and identity before resuming (or raise ValueError)."""
    completed: set[str] = set()
    for i, line in enumerate(output_path.read_text(encoding="utf8").splitlines(), 1):
        require(line.strip(), f"blank line in checkpoint at line {i}")
        obj = parse(line)
        require(
            isinstance(obj, dict)
            and isinstance(obj.get("id"), str)
            and isinstance(obj.get("text"), str)
            and isinstance(obj.get("execution_status"), str)
            and isinstance(obj.get("experiment_id"), str),
            f"incomplete or malformed checkpoint record at line {i}",
        )
        key = obj["id"]
        require(key in valid_ids, f"unknown request ID in checkpoint: {key}")
        require(key not in completed, f"duplicate ID in checkpoint: {key}")
        require(
            obj["experiment_id"] == expected_experiment_id,
            f"incompatible experiment_id in checkpoint at line {i}: "
            f"expected {expected_experiment_id[:12]}, got {obj['experiment_id'][:12]}",
        )
        completed.add(key)
    return completed


def run_experiment(
    requests_path: Path,
    output_path: Path,
    adapter: BaseVLMAdapter,
    *,
    profile: bool = False,
    resume: bool = True,
) -> dict[str, Any]:
    """Run checkpointed, resumable inference using unified preflight() authorization."""
    records = preflight(requests_path)
    root = requests_path.resolve().parent

    identity = compute_experiment_identity(
        adapter.config,
        requests_path,
        profile=profile,
        resolved_model_revision=adapter.resolved_model_revision,
        resolved_processor_revision=adapter.resolved_processor_revision,
    )
    exp_id = identity["experiment_id"]

    completed: set[str] = set()
    if output_path.exists():
        if not resume:
            raise FileExistsError(f"output already exists (resume=False): {output_path}")
        completed = _validate_existing_checkpoint(output_path, exp_id, set(records.keys()))

    meta_path = output_path.with_suffix(output_path.suffix + ".meta.json")
    if meta_path.exists():
        existing_meta = json.loads(meta_path.read_text(encoding="utf8"))
        require(
            existing_meta.get("experiment_id") == exp_id,
            "checkpoint metadata experiment_id mismatch",
        )

    if not adapter.loaded:
        adapter.load()

    output_path.parent.mkdir(parents=True, exist_ok=True)
    if not meta_path.exists():
        meta_path.write_text(json.dumps(identity, indent=2, sort_keys=True) + "\n", encoding="utf8")

    mode = "a" if (resume and output_path.is_file()) else "x"
    executed = 0
    skipped = 0

    with output_path.open(mode, encoding="utf8") as f:
        for key, row in records.items():
            if key in completed:
                skipped += 1
                continue
            img_path = (root / row["image"]).resolve()
            require(img_path.is_relative_to(root) and img_path.is_file(), "invalid image path")
            t_load = perf_counter()
            with Image.open(img_path) as im:
                pixels = im.convert("RGB")
                pixels.info.clear()
            load_ms = 1000.0 * (perf_counter() - t_load)

            try:
                out = adapter.predict(pixels, row["prompt"], profile=profile)
            except TimeoutError:
                out = AdapterOutput(raw_text="", execution_status="timeout", error="TimeoutError")
            except Exception as exc:
                out = AdapterOutput(
                    raw_text="", execution_status="error", error=f"{type(exc).__name__}: {exc}"
                )

            out.instrumentation.image_load_ms = load_ms
            if out.instrumentation.e2e_ms is not None:
                out.instrumentation.e2e_ms += load_ms
            if out.instrumentation.ttft_ms is not None:
                out.instrumentation.ttft_ms += load_ms
            timing_data = out.instrumentation.finalize()
            eval_timing = out.instrumentation.to_evaluator_timing()

            fmt_status = check_format_online(row["task"], out.raw_text)
            if out.execution_status == "timeout":
                failure_type = "timeout"
            elif out.execution_status == "error":
                failure_type = "runtime_error"
            elif out.finish_reason == "length":
                failure_type = "truncation"
            elif out.raw_text and REFUSAL_RE.search(out.raw_text):
                failure_type = "refusal"
            elif row["task"] == "kie" and fmt_status != "valid_json":
                failure_type = "invalid_serialization"
            else:
                failure_type = "unresolved"  # Correctness requires offline GT evaluation

            record: dict[str, Any] = {
                "id": key,
                "text": out.raw_text,
                "status": out.execution_status,
                "execution_status": out.execution_status,
                "format_status": fmt_status,
                "task_correctness": "unscored",
                "failure_type": failure_type,
                "finish_reason": out.finish_reason,
                "error": out.error,
                "experiment_id": exp_id,
                "model_key": adapter.config.model_key,
                "profile_mode": profile,
                "instrumentation": timing_data,
            }
            if eval_timing is not None:
                record["timing"] = eval_timing
            if out.bbox is not None:
                record["bbox"] = out.bbox
            f.write(json.dumps(record, allow_nan=False, ensure_ascii=False) + "\n")
            f.flush()
            executed += 1

    return {
        "experiment_id": exp_id,
        "total": len(records),
        "executed": executed,
        "skipped_resumed": skipped,
    }
