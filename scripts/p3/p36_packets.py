"""P3.6: per-image privacy + English annotation-audit packets for the archived P3.5 candidate.

    python -m scripts.p3.p36_packets
Writes private/p3/p3_6/review/. Planted errors (key kept apart) measure whether auditors actually check.
"""
import collections
import json
import random
import re
from pathlib import Path

from PIL import Image, ImageDraw

ARCHIVE = next(Path("private/p3/archive").glob("p3_5-*"))
OUT = Path("private/p3/p3_6/review")


def jl(p):
    with open(p, encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def main():
    pilot = jl(ARCHIVE / "bilingual_pilot.jsonl")
    ocr = {r["canonical_document_id"]: r["regions"] for r in jl(ARCHIVE / "gold/en_ocr.jsonl")}
    kie = {r["canonical_document_id"]: r["fields"] for r in jl(ARCHIVE / "gold/en_kie.jsonl")}
    qa = {r["question_id"]: r for r in jl(ARCHIVE / "gold/en_vqa.jsonl")}
    by_doc = collections.defaultdict(list)
    for p in pilot:
        by_doc[p["canonical_document_id"]].append(p)
    for d in ("packets", "out", "overlay"):
        (OUT / d).mkdir(parents=True, exist_ok=True)

    items = {}  # doc -> [dict]
    for d, rows in sorted(by_doc.items()):
        if rows[0]["language"] != "en":
            continue
        rows = sorted(rows, key=lambda r: (r["task"], r.get("question_id") or ""))
        out = []
        for r in rows:
            if r["task"] == "kie":
                out += [{"id": f"kie:{f['field_name']}", "field": f["field_name"], "value": f["value_original"]} for f in kie[d]]
            elif r["task"].startswith("vqa"):
                q = qa[r["question_id"]]
                item = {"id": f"qa:{q['question_id']}", "question": q["question_original"], "answers": q["answers_original"]}
                if r["task"] == "vqa_grounded":
                    item["evidence_boxes_px"] = [g["bbox_px"] for g in q["evidence"]["regions"]]
                out.append(item)
        items[d] = out
    rng = random.Random(3606)
    pool = [(d, i) for d, rows in sorted(items.items()) for i, x in enumerate(rows)
            if re.search(r"\d", str(x.get("value", x.get("answers", "")))) and "evidence_boxes_px" not in x]
    controls = {}
    for d, i in rng.sample(pool, 30):
        x = items[d][i]
        true = x.get("value") or x["answers"][0]
        pos = [k for k, ch in enumerate(true) if ch.isdigit()]
        k = rng.choice(pos)
        shown = true[:k] + str((int(true[k]) + rng.randint(1, 8)) % 10) + true[k + 1:]
        controls[f"{d}|{x['id']}"] = {"true": true, "shown": shown}

    meta, n = [], 0
    for d, rows in sorted(by_doc.items()):
        n += 1
        key = f"P{n:03d}"
        image = (ARCHIVE / rows[0]["image_path"]).resolve()
        en = rows[0]["language"] == "en"
        text = [f"# {key}", f"image: {image}"]
        boxes = [b for x in items.get(d, []) for b in x.get("evidence_boxes_px", [])]
        if boxes:
            im = Image.open(image).convert("RGB")
            draw = ImageDraw.Draw(im)
            for b in boxes:
                draw.rectangle(b, outline=(255, 0, 0), width=max(2, im.width // 600))
            path = (OUT / "overlay" / f"{key}.png").resolve()
            im.save(path)
            text.append(f"same image with the grounded evidence boxes drawn in red: {path}")
        if en:
            text += ["", "## annotation items to audit"]
            for x in items[d]:
                shown = controls.get(f"{d}|{x['id']}", {}).get("shown")
                y = dict(x)
                if shown:
                    y["value" if "value" in y else "answers"] = shown if "value" in y else [shown] + y["answers"][1:]
                text.append(json.dumps(y, ensure_ascii=False))
            if any(r["task"] == "ocr" for r in rows):
                text += ["", f"## item id `ocr`: {len(ocr[d])} annotated text regions [index, text]"]
                text += [f"{i}\t{g['text_nfc']}" for i, g in enumerate(ocr[d])]
        (OUT / "packets" / f"{key}.md").write_text("\n".join(text) + "\n", encoding="utf-8")
        meta.append({"key": key, "doc_id": d, "language": rows[0]["language"], "source": rows[0]["source_dataset"],
                     "ids": [x["id"] for x in items.get(d, [])] + (["ocr"] if en and any(r["task"] == "ocr" for r in rows) else [])})
    (OUT / "meta.json").write_text(json.dumps(meta, indent=0))
    (OUT / "control_key.json").write_text(json.dumps(controls, ensure_ascii=False, indent=0))
    groups = collections.defaultdict(list)
    for m in meta:
        groups["vi" if m["language"] == "vi" else "sroie" if m["source"] == "SROIE" else "en"].append(m["key"])
    batches = []
    for name, size in (("sroie", 30), ("en", 58), ("vi", 111)):
        keys = groups[name]
        batches += [{"kind": name, "keys": keys[i:i + size]} for i in range(0, len(keys), size)]
    (OUT / "batches.json").write_text(json.dumps(batches))
    for i, b in enumerate(batches):
        print(i, b["kind"], len(b["keys"]), b["keys"][0], b["keys"][-1], "contiguous" if int(b["keys"][-1][1:]) - int(b["keys"][0][1:]) + 1 == len(b["keys"]) else ",".join(k[1:] for k in b["keys"]))
    print("controls", len(controls))


if __name__ == "__main__":
    main()
