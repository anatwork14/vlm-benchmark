"""P2.0 VLM capability & diagnostic benchmark runtime.

Provides:
- ModelConfig and official Qwen3.5 model registry (0.8B / 2B / 4B / 9B)
- BaseVLMAdapter, MockVLMAdapter (CPU test double), and Qwen35Adapter (lazy, local_files_only)
- Non-double-counting StageTimer & InstrumentationRecord (null for unavailable metrics)
- Explicit failure taxonomy separating recognition, value, schema, refusal, truncation, timeout, error
- Checkpointed, resumable run_experiment() that preserves existing isolation guards
"""

from __future__ import annotations

import hashlib
import json
import re
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field
from pathlib import Path
from time import perf_counter
from typing import Any

from PIL import Image

from .evaluate import load, require
from .metrics import parse, tpot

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


@dataclass(frozen=True)
class ModelConfig:
    model_key: str
    revision: str | None = None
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
        payload = json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(payload.encode("utf8")).hexdigest()


@dataclass
class InstrumentationRecord:
    """Component timings (ms), memory (MiB), and token counts. None = unavailable."""

    image_load_ms: float | None = None
    preprocess_ms: float | None = None
    h2d_ms: float | None = None
    vision_ms: float | None = None
    merge_ms: float | None = None
    prefill_ms: float | None = None
    decode_ms: float | None = None
    parse_ms: float | None = None
    ttft_ms: float | None = None
    tpot_ms: float | None = None
    e2e_ms: float | None = None
    peak_alloc_mib: float | None = None
    peak_reserved_mib: float | None = None
    input_text_tokens: int | None = None
    visual_tokens_pre_merge: int | None = None
    visual_tokens_post_merge: int | None = None
    generated_tokens: int | None = None
    throughput_tok_s: float | None = None
    profile_mode: bool = False

    def finalize(self) -> dict[str, Any]:
        if (
            self.tpot_ms is None
            and self.ttft_ms is not None
            and self.decode_ms is not None
            and self.generated_tokens is not None
            and self.generated_tokens > 1
        ):
            self.tpot_ms = tpot(self.ttft_ms, self.ttft_ms + self.decode_ms, self.generated_tokens)
        if (
            self.throughput_tok_s is None
            and self.generated_tokens is not None
            and self.e2e_ms is not None
            and self.e2e_ms > 0
        ):
            self.throughput_tok_s = round(self.generated_tokens / (self.e2e_ms / 1000.0), 4)
        return asdict(self)


class StageTimer:
    """Simple monotonic timer for non-nested stages (optional CUDA sync)."""

    def __init__(self, use_cuda: bool = False) -> None:
        self.use_cuda = use_cuda
        self._start: float | None = None
        self._torch: Any = None
        if use_cuda:
            import torch

            self._torch = torch

    def __enter__(self) -> "StageTimer":
        if self.use_cuda and self._torch is not None:
            self._torch.cuda.synchronize()
        self._start = perf_counter()
        self.elapsed_ms = 0.0
        return self

    def __exit__(self, *_: object) -> None:
        if self.use_cuda and self._torch is not None:
            self._torch.cuda.synchronize()
        self.elapsed_ms = 1000.0 * (perf_counter() - (self._start or perf_counter()))


@dataclass
class AdapterOutput:
    raw_text: str
    status: str = "ok"
    bbox: list[float] | None = None
    finish_reason: str | None = None
    error: str | None = None
    instrumentation: InstrumentationRecord = field(default_factory=InstrumentationRecord)


def classify_outcome(
    task: str,
    raw_text: str,
    status: str = "ok",
    *,
    gt: Any = None,
    finish_reason: str | None = None,
    generated_tokens: int | None = None,
    max_new_tokens: int | None = None,
    kie_profile: str = "header_only",
) -> str:
    """Classify a single prediction without repairing or modifying raw_text."""
    if status == "timeout":
        return "timeout"
    if status == "error":
        return "runtime_error"
    if finish_reason == "length" or (
        generated_tokens is not None
        and max_new_tokens is not None
        and generated_tokens >= max_new_tokens
    ):
        return "truncation"
    if raw_text and REFUSAL_RE.search(raw_text):
        return "refusal"
    if task == "kie":
        try:
            obj = parse(raw_text)
        except ValueError:
            return "invalid_serialization"
        if not isinstance(obj, dict) or "header" not in obj or not isinstance(obj["header"], dict):
            return "invalid_serialization"
        if gt is not None and isinstance(gt, dict) and "header" in gt:
            req_keys = set(gt["header"].keys())
            pred_keys = set(obj["header"].keys())
            if not req_keys.issubset(pred_keys) or any(
                obj["header"].get(k) in (None, "") for k in req_keys
            ):
                return "missing_field"
            if obj["header"] != gt["header"]:
                return "incorrect_value"
        return "ok"
    if gt is not None and isinstance(gt, str) and raw_text != gt:
        return "recognition_error" if task == "ocr" else "incorrect_value"
    return "ok"


class BaseVLMAdapter(ABC):
    """Abstract native, unmodified VLM inference adapter."""

    def __init__(self, config: ModelConfig) -> None:
        self.config = config
        self.loaded = False

    @abstractmethod
    def load(self) -> None:
        """Load model and processor once."""

    @abstractmethod
    def predict(
        self, image: Image.Image, prompt: str, *, profile: bool = False
    ) -> AdapterOutput:
        """Run inference on RGB pixels and prompt only."""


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
                status=resp.status,
                bbox=resp.bbox,
                finish_reason=resp.finish_reason,
                error=resp.error,
                instrumentation=InstrumentationRecord(profile_mode=profile),
            )
        inst = out.instrumentation
        inst.profile_mode = profile
        inst.input_text_tokens = max(1, len(prompt.split()))
        inst.generated_tokens = len(out.raw_text.split()) if out.raw_text else 0
        inst.visual_tokens_pre_merge = 64 if profile else None
        inst.visual_tokens_post_merge = 16 if profile else None
        inst.e2e_ms = 1000.0 * (perf_counter() - t0)
        if profile:
            inst.preprocess_ms = 0.0
            inst.h2d_ms = None
            inst.vision_ms = None
            inst.merge_ms = None
            inst.prefill_ms = None
            inst.decode_ms = None
            inst.parse_ms = 0.0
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
        if self.config.revision:
            proc_kwargs["revision"] = self.config.revision
        if self.config.min_pixels is not None:
            proc_kwargs["min_pixels"] = self.config.min_pixels
        if self.config.max_pixels is not None:
            proc_kwargs["max_pixels"] = self.config.max_pixels

        self._processor = AutoProcessor.from_pretrained(self.config.hf_id, **proc_kwargs)
        self._model = AutoModelForImageTextToText.from_pretrained(self.config.hf_id, **kwargs)
        if self.config.device != "auto":
            self._model.to(self.config.device)
        self._model.eval()
        self.loaded = True

    def predict(
        self, image: Image.Image, prompt: str, *, profile: bool = False
    ) -> AdapterOutput:
        require(self.loaded, "adapter not loaded")
        torch = self._torch
        use_cuda = torch.cuda.is_available() and str(self._model.device).startswith("cuda")
        inst = InstrumentationRecord(profile_mode=profile)
        t_all = perf_counter()

        if use_cuda and profile:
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
            text_in = self._processor.apply_chat_template(
                messages,
                tokenize=False,
                add_generation_prompt=True,
                enable_thinking=self.config.thinking_mode,
            )
            inputs = self._processor(text=[text_in], images=[image], return_tensors="pt")
        inst.preprocess_ms = t_prep.elapsed_ms

        with StageTimer(use_cuda=use_cuda) as t_h2d:
            inputs = {k: v.to(self._model.device) for k, v in inputs.items()}
        inst.h2d_ms = t_h2d.elapsed_ms

        if "input_ids" in inputs:
            inst.input_text_tokens = int(inputs["input_ids"].shape[-1])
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
            if self.config.temperature is not None:
                gen_kwargs["temperature"] = self.config.temperature
            if self.config.top_p is not None:
                gen_kwargs["top_p"] = self.config.top_p

        with StageTimer(use_cuda=use_cuda) as t_gen:
            with torch.inference_mode():
                out_ids = self._model.generate(**inputs, **gen_kwargs)
        # Do not double-count nested stages: vision/merge/prefill/decode stay null
        # unless dedicated architecture hooks are attached during profiling.
        inst.decode_ms = t_gen.elapsed_ms if not profile else None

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
            status="ok",
            finish_reason=finish_reason,
            instrumentation=inst,
        )


def _check_authorized(requests_path: Path) -> None:
    """Enforce the exact same pre-inference authorization guard as docfaith.inference."""
    root = requests_path.resolve().parent
    manifest_path = root / "manifest.jsonl"
    if not manifest_path.is_file():
        raise ValueError(
            "companion manifest.jsonl required next to requests.jsonl for authorization check"
        )
    rows = load(manifest_path)
    for key, row in rows.items():
        require(
            row.get("origin") == "synthetic"
            and row.get("pii_status") in ("no_pii_verified", "redacted_verified"),
            f"unauthorized real or unverified record blocked before inference: {key}",
        )


def run_experiment(
    requests_path: Path,
    output_path: Path,
    adapter: BaseVLMAdapter,
    *,
    profile: bool = False,
    resume: bool = True,
) -> dict[str, int]:
    """Run checkpointed, resumable inference logging one JSONL row per request."""
    _check_authorized(requests_path)
    root = requests_path.resolve().parent
    records = load(requests_path)
    if not adapter.loaded:
        adapter.load()

    completed: set[str] = set()
    if resume and output_path.is_file():
        for line in output_path.read_text(encoding="utf8").splitlines():
            if line.strip():
                obj = parse(line)
                if isinstance(obj, dict) and isinstance(obj.get("id"), str):
                    completed.add(obj["id"])

    output_path.parent.mkdir(parents=True, exist_ok=True)
    mode = "a" if (resume and output_path.is_file()) else "x"
    executed = 0
    skipped = 0
    cfg_sha = adapter.config.config_sha256()

    with output_path.open(mode, encoding="utf8") as f:
        for key, row in records.items():
            require(
                set(row) == {"id", "image", "task", "prompt", "language"},
                "expected label-free requests",
            )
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
                out = AdapterOutput(raw_text="", status="timeout", error="TimeoutError")
            except Exception as exc:
                out = AdapterOutput(
                    raw_text="", status="error", error=f"{type(exc).__name__}: {exc}"
                )

            out.instrumentation.image_load_ms = load_ms
            timing_data = out.instrumentation.finalize()
            failure = classify_outcome(
                row["task"],
                out.raw_text,
                out.status,
                finish_reason=out.finish_reason,
                generated_tokens=out.instrumentation.generated_tokens,
                max_new_tokens=adapter.config.max_new_tokens,
            )
            record = {
                "id": key,
                "text": out.raw_text,
                "status": out.status,
                "failure_type": failure,
                "finish_reason": out.finish_reason,
                "error": out.error,
                "config_sha256": cfg_sha,
                "model_key": adapter.config.model_key,
                "profile_mode": profile,
                "instrumentation": timing_data,
            }
            if out.bbox is not None:
                record["bbox"] = out.bbox
            f.write(json.dumps(record, allow_nan=False, ensure_ascii=False) + "\n")
            f.flush()
            executed += 1

    return {"total": len(records), "executed": executed, "skipped_resumed": skipped}
