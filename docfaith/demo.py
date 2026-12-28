"""Render original synthetic unit-test documents and deliberately imperfect predictions."""

import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def write(path, rows):
    path.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
        encoding="utf8",
    )


def generate(folder, config, font):
    dst = Path(folder)
    dst.mkdir(parents=True, exist_ok=False)
    cfg = json.loads(Path(config).read_text(encoding="utf8"))
    face = ImageFont.truetype(font, 30)
    samples, requests, oracle, baseline = [], [], [], []
    for lang, p in cfg["languages"].items():
        for variant, (a, b) in cfg["variants"].items():
            doc = f"{lang}-{variant}"
            image = Image.new("RGB", (520, 300), "white")
            draw = ImageDraw.Draw(image)
            cells = [
                (30, 18, p["title"]),
                (30, 85, p["item"]),
                (300, 85, p["price"]),
                (30, 150, "A"),
                (300, 150, a),
                (30, 215, "B"),
                (300, 215, b),
            ]
            for x, y, t in cells:
                draw.text((x, y), t, font=face, fill="#142739")
            for y in (70, 135, 200, 265):
                draw.line((20, y, 495, y), fill="#7895ae", width=2)
            image.save(dst / f"{doc}.png")
            box = list(draw.textbbox((300, 150), a, font=face))
            gold = {
                "ocr": f"{p['title']}\n{p['item']} {p['price']}\nA {a}\nB {b}",
                "kie": {
                    "header": {"title": p["title"]},
                    "line_items": [{"sku": "A", "price": a}, {"sku": "B", "price": b}],
                },
                "vqa": a,
            }
            for task, value in gold.items():
                key = doc + "-" + task
                req = {
                    "id": key,
                    "image": f"{doc}.png",
                    "prompt": p[task],
                    "task": task,
                    "language": lang,
                }
                requests.append(req)
                sample = dict(
                    **req,
                    doc_id=doc,
                    cluster_id="paired-template-1",
                    template_id="price-list",
                    parent_id=lang,
                    variant=variant,
                    source="synthetic",
                    revision=cfg["version"],
                    split="smoke",
                    pii_status="no_pii_verified",
                    origin="synthetic",
                    source_access="public",
                    gt=value,
                )
                answer = {
                    "id": key,
                    "text": json.dumps(value, ensure_ascii=False)
                    if task == "kie"
                    else value,
                }
                if task == "vqa":
                    sample["bbox"] = box
                    sample["task_profile"] = "answer_only_vqa"
                    answer["bbox"] = box
                elif task == "ocr":
                    sample["task_profile"] = "document_ocr"
                elif task == "kie":
                    sample["task_profile"] = "kie_standard"
                    sample["kie_profile"] = "header_with_line_items"
                samples.append(sample)
                oracle.append(answer)
                baseline.append({"id": key, "text": "75" if task == "vqa" else ""})
    for name, items in [
        ("manifest", samples),
        ("requests", requests),
        ("oracle", oracle),
        ("constant", baseline),
    ]:
        write(dst / f"{name}.jsonl", items)
