"""Label-free request builder + leakage checks.

Requests contain ONLY {id,image,task,prompt,language}. Prompts are derived from
fixed templates plus the source question; they never include gold answers,
evidence boxes, or field values. ``check_requests`` re-derives each request and
rejects any extra key or divergence. Building a request does NOT authorize
inference: ``inference_authorized`` is hard false.
"""
from __future__ import annotations

from .common import INFERENCE_AUTHORIZED

REQUEST_KEYS = ("id", "image", "task", "prompt", "language")
TEMPLATES = {
    ("ocr_document", "en"): "Transcribe all text in this document image. Return only the text.",
    ("ocr_document", "vi"): "Chép lại toàn bộ văn bản trong ảnh tài liệu này. Chỉ trả về văn bản.",
    ("ocr_region", "en"): "Transcribe the exact text shown in this cropped document region. Return only the text.",
    ("ocr_region", "vi"): "Đọc chính xác văn bản trong ảnh cắt vùng tài liệu này. Chỉ trả về văn bản gốc.",
    ("kie_standard", "en"): "Extract the requested fields from this document as strict JSON.",
    ("kie_standard", "vi"): "Trích xuất các trường được yêu cầu từ tài liệu này dưới dạng JSON chặt chẽ.",
}
VQA_SUFFIX_GROUNDED = {"en": " Also return the evidence bounding box in pixel coordinates.",
                       "vi": " Đồng thời trả về hộp giới hạn bằng chứng theo tọa độ điểm ảnh."}


def build_prompt(task: str, language: str, question: str | None = None, fields: list[str] | None = None) -> str:
    if task in ("vqa_answer_only", "vqa_grounded"):
        p = question or ""
        return p + (VQA_SUFFIX_GROUNDED[language] if task == "vqa_grounded" else "")
    base = TEMPLATES[(task, language)]
    if task == "kie_standard" and fields:
        base += " Fields: " + ", ".join(fields) + "."
    return base


def build_request(rid: str, image: str, task: str, language: str, **kw) -> dict:
    return {"id": rid, "image": image, "task": task, "language": language,
            "prompt": build_prompt(task, language, **kw)}


def check_requests(requests: list[dict], sources: dict[str, dict]) -> list[str]:
    """sources: id -> {task, language, question?, fields?, gold_strings:[...]}. Returns errors."""
    errs = []
    if INFERENCE_AUTHORIZED:
        errs.append("INFERENCE_AUTHORIZED must be False")
    for r in requests:
        if tuple(sorted(r)) != tuple(sorted(REQUEST_KEYS)):
            errs.append(f"{r.get('id')}: request keys {sorted(r)}")
            continue
        s = sources.get(r["id"])
        if s is None:
            errs.append(f"{r['id']}: no source record"); continue
        exp = build_prompt(s["task"], s["language"], s.get("question"), s.get("fields"))
        if r["prompt"] != exp:
            errs.append(f"{r['id']}: prompt diverges from template (possible leakage)")
        for g in s.get("gold_strings", []):
            if len(g) >= 6 and g in r["prompt"] and g not in (s.get("question") or ""):
                errs.append(f"{r['id']}: gold string present in prompt")
    return errs
