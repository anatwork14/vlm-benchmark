"""Original deterministic multi-template synthetic diagnostic benchmark (P2.3).

Completely independent of STARLIGHT and BIND. Generates:
- 10 template families
- 2 languages (vi, en)
- 5 original documents per template per language (100 originals)
- 4 counterfactual variants: O (original), S (redraw), T (target edit), R (rival edit)
- 400 rendered PNG images
- 4 task profiles per image: document_ocr, kie_standard, answer_only_vqa, grounded_vqa
- 1,600 total requests per model

Development-only synthetic dataset (origin="synthetic", pii_status="no_pii_verified").
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from .demo import write
from .evaluate import check_box

GENERATOR_VERSION = "p2.3-synth-v1.0"
DEFAULT_SEED = "docfaith-p2-3-independent-synth-2026"

FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
]

# 10 distinct original template families controlling layout, header pos, density,
# numeric length, locale format, and image resolution.
TEMPLATES: list[dict[str, Any]] = [
    {"id": "tmpl_01_compact_invoice", "size": (640, 360), "font_size": 22, "header_pos": "top", "rows": 2, "num_len": 2, "locale": "plain", "accent": "#1e3a5f"},
    {"id": "tmpl_02_wide_statement", "size": (820, 380), "font_size": 20, "header_pos": "top", "rows": 3, "num_len": 3, "locale": "plain", "accent": "#2d4a22"},
    {"id": "tmpl_03_dense_ledger", "size": (760, 500), "font_size": 17, "header_pos": "top", "rows": 5, "num_len": 4, "locale": "thousands", "accent": "#4a235a"},
    {"id": "tmpl_04_receipt_narrow", "size": (480, 520), "font_size": 19, "header_pos": "top", "rows": 3, "num_len": 3, "locale": "decimal2", "accent": "#333333"},
    {"id": "tmpl_05_shifted_header", "size": (720, 420), "font_size": 21, "header_pos": "offset", "rows": 2, "num_len": 3, "locale": "plain", "accent": "#7b241c"},
    {"id": "tmpl_06_small_font_table", "size": (680, 380), "font_size": 14, "header_pos": "top", "rows": 4, "num_len": 4, "locale": "thousands", "accent": "#1b4f72"},
    {"id": "tmpl_07_large_print_card", "size": (860, 480), "font_size": 28, "header_pos": "top", "rows": 2, "num_len": 2, "locale": "plain", "accent": "#0e6251"},
    {"id": "tmpl_08_centered_summary", "size": (740, 440), "font_size": 20, "header_pos": "center", "rows": 3, "num_len": 5, "locale": "thousands", "accent": "#512e5f"},
    {"id": "tmpl_09_decimal_quote", "size": (700, 420), "font_size": 21, "header_pos": "top", "rows": 3, "num_len": 3, "locale": "decimal2", "accent": "#154360"},
    {"id": "tmpl_10_multi_item_sheet", "size": (840, 540), "font_size": 18, "header_pos": "offset", "rows": 6, "num_len": 4, "locale": "thousands", "accent": "#6e2c00"},
]

LANG_TEXT = {
    "vi": {
        "titles": ["BẢNG GIÁ DỊCH VỤ", "BÁO CÁO TÀI CHÍNH", "PHIẾU ĐƠN GIÁ", "BẢNG TỔNG HỢP CHI PHÍ", "HÓA ĐƠN ĐỐI SOÁT"],
        "col_sku": "Mã hàng",
        "col_val": "Đơn giá",
        "sku_prefix": "M",
        "ocr_prompt": "Chép nguyên văn toàn bộ chữ trong tài liệu này. Chỉ trả về văn bản.",
        "kie_prompt": 'Trích xuất tiêu đề và từng dòng theo đúng JSON: {"header":{"title":...},"line_items":[{"sku":...,"price":...}]}',
        "vqa_prompt": "Đơn giá của mã hàng {sku} là bao nhiêu? Chỉ trả về giá trị.",
        "gvqa_prompt": 'Đơn giá của mã hàng {sku} là bao nhiêu? Trả về đúng JSON: {{"answer":"...","bbox":[left,top,right,bottom]}}',
    },
    "en": {
        "titles": ["SERVICE PRICE LIST", "FINANCIAL SUMMARY", "UNIT PRICE SHEET", "COST SCHEDULE", "RECONCILIATION NOTE"],
        "col_sku": "SKU",
        "col_val": "Price",
        "sku_prefix": "S",
        "ocr_prompt": "Transcribe all text in this document image exactly. Return only the text.",
        "kie_prompt": 'Extract header and line items as strict JSON: {"header":{"title":...},"line_items":[{"sku":...,"price":...}]}',
        "vqa_prompt": "What is the price of SKU {sku}? Return only the value.",
        "gvqa_prompt": 'What is the price of SKU {sku}? Return strict JSON: {{"answer":"...","bbox":[left,top,right,bottom]}}',
    },
}


def find_font(font_path: str | None = None) -> str:
    if font_path and Path(font_path).is_file():
        return font_path
    for p in FONT_CANDIDATES:
        if Path(p).is_file():
            return p
    raise FileNotFoundError("No Vietnamese-capable TTF font found; pass --font /path/to/font.ttf")


def _fmt_number(val: int, locale: str, lang: str) -> str:
    if locale == "thousands":
        sep = "." if lang == "vi" else ","
        return f"{val:,}".replace(",", sep)
    if locale == "decimal2":
        dec_sep = "," if lang == "vi" else "."
        return f"{val}{dec_sep}50"
    return str(val)


def _sample_values(rng: random.Random, num_len: int) -> tuple[int, int, int]:
    lo = 10 ** (num_len - 1)
    hi = (10 ** num_len) - 1
    orig = rng.randint(lo, hi)
    target = rng.randint(lo, hi)
    while target == orig:
        target = rng.randint(lo, hi)
    rival = rng.randint(lo, hi)
    while rival in (orig, target):
        rival = rng.randint(lo, hi)
    return orig, target, rival


def _render_doc(
    tmpl: dict[str, Any],
    lang: str,
    title: str,
    items: list[tuple[str, str]],
    target_idx: int,
    font_file: str,
    out_path: Path,
    *,
    jitter_px: int = 0,
) -> tuple[list[int], int]:
    w, h = tmpl["size"]
    fsize = tmpl["font_size"]
    font = ImageFont.truetype(font_file, fsize)
    im = Image.new("RGB", (w, h), "white")
    draw = ImageDraw.Draw(im)
    lt = LANG_TEXT[lang]
    accent = tmpl["accent"]

    # Header placement
    x0 = 28 + jitter_px
    y_hdr = 20 + jitter_px
    if tmpl["header_pos"] == "offset":
        x_hdr = x0 + 60
    elif tmpl["header_pos"] == "center":
        tb = draw.textbbox((0, 0), title, font=font)
        x_hdr = max(x0, (w - (tb[2] - tb[0])) // 2)
    else:
        x_hdr = x0

    draw.text((x_hdr, y_hdr), title, font=font, fill=accent)
    y_cur = y_hdr + fsize + 24
    draw.line((20, y_cur - 8, w - 20, y_cur - 8), fill=accent, width=2)

    col_val_x = int(w * 0.58) + jitter_px
    draw.text((x0, y_cur), lt["col_sku"], font=font, fill="#1f2933")
    draw.text((col_val_x, y_cur), lt["col_val"], font=font, fill="#1f2933")
    y_cur += fsize + 16
    draw.line((20, y_cur - 6, w - 20, y_cur - 6), fill="#9aa5b1", width=1)

    target_bbox = None
    char_px_height = 0
    row_step = max(fsize + 18, int((h - y_cur - 20) / max(len(items), 1)))
    for i, (sku, price) in enumerate(items):
        y_row = y_cur + i * row_step
        draw.text((x0, y_row), sku, font=font, fill="#102a43")
        draw.text((col_val_x, y_row), price, font=font, fill="#102a43")
        bb = list(draw.textbbox((col_val_x, y_row), price, font=font))
        if i == target_idx:
            target_bbox = bb
            char_px_height = bb[3] - bb[1]
        draw.line((20, y_row + fsize + 8, w - 20, y_row + fsize + 8), fill="#d9e2ec", width=1)

    assert target_bbox is not None and check_box(target_bbox, w, h), (
        f"invalid rendered bbox {target_bbox} for size {(w, h)}"
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    im.save(out_path, format="PNG")
    return target_bbox, char_px_height


def generate_p2_dataset(
    out_dir: Path,
    *,
    seed: str = DEFAULT_SEED,
    font_path: str | None = None,
    docs_per_template_lang: int = 5,
) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    img_dir = out_dir / "images"
    img_dir.mkdir(exist_ok=True)
    font_file = find_font(font_path)

    manifest: list[dict[str, Any]] = []
    requests: list[dict[str, Any]] = []
    doc_records: list[dict[str, Any]] = []
    rng = random.Random(hashlib.sha256(seed.encode("utf8")).hexdigest())

    for tmpl in TEMPLATES:
        tid = tmpl["id"]
        for lang in ("vi", "en"):
            lt = LANG_TEXT[lang]
            for di in range(docs_per_template_lang):
                parent_id = f"{tid}__{lang}__{di:02d}"
                cluster_id = f"{tid}__{di:02d}"
                title = lt["titles"][di % len(lt["titles"])]
                nrows = tmpl["rows"]
                skus = [f"{lt['sku_prefix']}{r + 1}" for r in range(nrows)]
                target_idx = di % nrows
                rival_idx = (target_idx + 1) % nrows
                orig_int, tgt_int, riv_int = _sample_values(rng, tmpl["num_len"])
                orig_s = _fmt_number(orig_int, tmpl["locale"], lang)
                tgt_s = _fmt_number(tgt_int, tmpl["locale"], lang)
                riv_s = _fmt_number(riv_int, tmpl["locale"], lang)
                extras = [
                    _fmt_number(rng.randint(10 ** (tmpl["num_len"] - 1), 10 ** tmpl["num_len"] - 1), tmpl["locale"], lang)
                    for _ in range(nrows)
                ]

                for variant in ("O", "S", "T", "R"):
                    vals = list(extras)
                    # Repeated value between target and rival on O, S
                    if variant in ("O", "S"):
                        vals[target_idx] = orig_s
                        vals[rival_idx] = orig_s
                        exp_ans = orig_s
                    elif variant == "T":
                        vals[target_idx] = tgt_s
                        vals[rival_idx] = orig_s
                        exp_ans = tgt_s
                    else:
                        vals[target_idx] = orig_s
                        vals[rival_idx] = riv_s
                        exp_ans = orig_s

                    items = list(zip(skus, vals))
                    doc_id = f"{parent_id}__{variant}"
                    img_rel = f"images/{doc_id}.png"
                    jitter = 2 if variant == "S" else 0
                    bbox, char_h = _render_doc(
                        tmpl, lang, title, items, target_idx, font_file, out_dir / img_rel, jitter_px=jitter
                    )
                    ocr_gt = "\n".join(
                        [title, f"{lt['col_sku']} {lt['col_val']}"]
                        + [f"{s} {v}" for s, v in items]
                    )
                    kie_gt = {
                        "header": {"title": title},
                        "line_items": [{"sku": s, "price": v} for s, v in items],
                    }
                    doc_records.append(
                        {
                            "doc_id": doc_id,
                            "parent_id": parent_id,
                            "template_id": tid,
                            "language": lang,
                            "variant": variant,
                            "image": img_rel,
                            "resolution": list(tmpl["size"]),
                            "font_family": Path(font_file).name,
                            "font_size": tmpl["font_size"],
                            "char_pixel_height": char_h,
                            "numeric_length": tmpl["num_len"],
                            "locale": tmpl["locale"],
                            "header_position": tmpl["header_pos"],
                            "table_density_rows": nrows,
                            "has_repeated_values": variant in ("O", "S", "T"),
                            "target_rival_row_distance": abs(rival_idx - target_idx),
                            "target_sku": skus[target_idx],
                            "rival_sku": skus[rival_idx],
                            "target_bbox": bbox,
                        }
                    )

                    common = {
                        "doc_id": doc_id,
                        "cluster_id": cluster_id,
                        "template_id": tid,
                        "parent_id": parent_id,
                        "source": "docfaith-p2-synth",
                        "revision": GENERATOR_VERSION,
                        "split": "p2_dev",
                        "language": lang,
                        "variant": variant,
                        "image": img_rel,
                        "origin": "synthetic",
                        "source_access": "public",
                        "pii_status": "no_pii_verified",
                    }
                    tasks = [
                        ("ocr", "document_ocr", lt["ocr_prompt"], ocr_gt, None, None),
                        ("kie", "kie_standard", lt["kie_prompt"], kie_gt, None, "header_with_line_items"),
                        ("vqa", "answer_only_vqa", lt["vqa_prompt"].format(sku=skus[target_idx]), exp_ans, "ao", None),
                        ("vqa", "grounded_vqa", lt["gvqa_prompt"].format(sku=skus[target_idx]), exp_ans, "grd", None),
                    ]
                    for task, profile, prompt, gt, q_suffix, kprof in tasks:
                        rid = f"{doc_id}__{profile}"
                        req = {
                            "id": rid,
                            "image": img_rel,
                            "task": task,
                            "prompt": prompt,
                            "language": lang,
                        }
                        requests.append(req)
                        row: dict[str, Any] = {
                            **common,
                            **req,
                            "task_profile": profile,
                            "gt": gt,
                        }
                        if q_suffix is not None:
                            row["question_id"] = f"{parent_id}__{q_suffix}"
                        if kprof is not None:
                            row["kie_profile"] = kprof
                        if profile == "grounded_vqa":
                            row["bbox"] = bbox
                        manifest.append(row)

    write(out_dir / "manifest.jsonl", manifest)
    write(out_dir / "requests.jsonl", requests)
    write(out_dir / "render_metadata.jsonl", doc_records)
    summary = {
        "generator_version": GENERATOR_VERSION,
        "seed": seed,
        "font_file": font_file,
        "template_families": len(TEMPLATES),
        "languages": ["vi", "en"],
        "originals": len(TEMPLATES) * 2 * docs_per_template_lang,
        "rendered_images": len(doc_records),
        "requests_per_model": len(manifest),
        "tasks": ["document_ocr", "kie_standard", "answer_only_vqa", "grounded_vqa"],
    }
    (out_dir / "dataset_summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf8"
    )
    return summary


def main() -> None:
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out_dir", type=Path)
    p.add_argument("--seed", default=DEFAULT_SEED)
    p.add_argument("--font", default=None)
    p.add_argument("--docs-per-template-lang", type=int, default=5)
    args = p.parse_args()
    summary = generate_p2_dataset(
        args.out_dir,
        seed=args.seed,
        font_path=args.font,
        docs_per_template_lang=args.docs_per_template_lang,
    )
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
