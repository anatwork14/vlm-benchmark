"""P3.7: privacy-preserving derivatives of VRDU forms, and the packets for their independent re-check.

    python -m scripts.p3.p37_redact
A derivative blacks out every area the privacy reviewer listed, drops any KIE field that the black areas touch or that
failed the first audit, and needs at least MIN_FIELDS left. It has its own id and digest and names its parent. It counts
only if a second reviewer finds no personal information left and accepts every remaining field, and it must pass the
overlap screen again.
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

from .common import sha256_bytes

WORK = Path("private/p3/p3_7")
EN, OUT = WORK / "english", WORK / "redacted"
MIN_FIELDS, PAD = 5, 3


def intersects(a, b) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def surviving_fields(kie: dict, evidence_norm: dict, boxes: list, size: tuple, verdicts: dict) -> dict:
    """Fields whose evidence no black box touches and whose value was not found wrong."""
    w, h = size
    keep = {}
    for field, value in kie.items():
        e = evidence_norm.get(field)
        if not e or verdicts.get(f"kie:{field}") != "OK":
            continue
        if any(intersects([e[0] * w, e[1] * h, e[2] * w, e[3] * h], b) for b in boxes):
            continue
        keep[field] = value
    return keep


def main():
    inv = {r["id"]: r for r in map(json.loads, (EN / "inventory.jsonl").read_text().splitlines())}
    control = json.loads((EN / "review/control_key.json").read_text())
    for d in ("images", "packets", "out"):
        (OUT / d).mkdir(parents=True, exist_ok=True)
    rows, skipped = [], {"no_boxes": 0, "too_few_fields": 0}
    for m in json.loads((EN / "review/meta.json").read_text()):
        if m["source"] != "VRDU-AdBuy":
            continue
        review = json.loads((EN / "review/out" / f"{m['key']}.json").read_text())
        if review["privacy"]["level"] != "personal":
            continue
        r = inv[m["id"]]
        boxes = [[b[0] - PAD, b[1] - PAD, b[2] + PAD, b[3] + PAD] for b in review["privacy"].get("boxes") or []
                 if len(b) == 4 and b[2] > b[0] and b[3] > b[1]]
        if not boxes:
            skipped["no_boxes"] += 1
            continue
        im = Image.open(r["path"]).convert("RGB")
        verdicts = {x["id"]: x["verdict"] for x in review.get("items") or []}
        # a planted value was shown instead of the publisher's: that field is judged by the second reviewer
        for field in r["kie"]:
            if f"{r['id']}|kie:{field}" in control:
                verdicts[f"kie:{field}"] = "OK"
        keep = surviving_fields(r["kie"], r["evidence_norm"], boxes, im.size, verdicts)
        if len(keep) < MIN_FIELDS:
            skipped["too_few_fields"] += 1
            continue
        draw = ImageDraw.Draw(im)
        for b in boxes:
            draw.rectangle(b, fill=(0, 0, 0))
        path = OUT / "images" / f"{r['id']}-r1.png"
        im.save(path)
        rows.append({**r, "id": f"{r['id']}-r1", "parent_id": r["id"], "parent_file_sha256": r["file_sha256"],
                     "path": str(path), "file_sha256": sha256_bytes(path.read_bytes()), "kie": keep,
                     "evidence_norm": {k: r["evidence_norm"][k] for k in keep},
                     "fields_removed": sorted(set(r["kie"]) - set(keep)), "redaction_boxes": boxes,
                     "provenance": "publisher_human_ai_redacted"})
    (OUT / "inventory.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n"
                                                 for r in rows), encoding="utf-8")
    meta = []
    for n, r in enumerate(rows, 1):
        key = f"D{n:03d}"
        items = [f"kie:{f}" for f in r["kie"]]
        text = [f"# {key}", f"image: {Path(r['path']).resolve()}", "", "annotation items:"]
        text += [json.dumps({"id": f"kie:{f}", "field": f, "value": v}, ensure_ascii=False) for f, v in r["kie"].items()]
        (OUT / "packets" / f"{key}.md").write_text("\n".join(text) + "\n", encoding="utf-8")
        meta.append({"key": key, "id": r["id"], "ids": items})
    (OUT / "meta.json").write_text(json.dumps(meta, indent=0))
    (OUT / "INSTRUCTIONS.md").write_text("""# Re-check of redacted forms
For each key: Read packets/KEY.md, VIEW the image (crop and enlarge headers, footers, signature lines and contact
blocks with /home/anbui/projects/vlm-benchmark-p3/.venv-p3/bin/python -I), then write out/KEY.json:
{"key":"D001","residual_personal":false,"note":"","items":[{"id":"kie:gross_amount","verdict":"OK"}]}
residual_personal is true if ANY information about an identifiable natural person is still visible anywhere outside
the black boxes, wholly or partly: a person's name (also a candidate's name inside a committee or product text),
signature, handwriting, initials that identify someone, personal or work e-mail or direct phone of a named person,
personal address or id. Company names, station call signs and company addresses are not personal. When unsure: true.
Never copy a personal value into your output.
Judge every item: OK only if the value is what the form states for that field and it is fully visible (not cut by a
black box); otherwise WRONG, AMBIGUOUS or UNVERIFIABLE with a short "issue".
Write only into out/ and your scratch folder. No network, no git, no scripted verdicts.
""", encoding="utf-8")
    keys = [m["key"] for m in meta]
    print("derivatives", len(rows), "skipped", skipped,
          "batches", [(keys[i], keys[min(i + 45, len(keys)) - 1]) for i in range(0, len(keys), 45)])


def charts():
    """Chart and table images whose personal information a reviewer found separable from every question."""
    src, out = WORK / "derivatives", WORK / "derivatives/v1"
    for d in ("images", "out"):
        (out / d).mkdir(parents=True, exist_ok=True)
    meta, rows = json.loads((src / "meta.json").read_text()), []
    for m in meta:
        r = json.loads((src / "out" / f"{m['key']}.json").read_text())
        boxes = [b for b in r.get("boxes") or [] if len(b) == 4 and b[2] > b[0] and b[3] > b[1]]
        if r.get("separable") is not True or not boxes:
            continue
        im = Image.open(m["path"]).convert("RGB")
        draw = ImageDraw.Draw(im)
        for b in boxes:
            draw.rectangle(b, fill=(0, 0, 0))
        path = out / "images" / f"{m['id']}-r1.png"
        im.save(path)
        questions = [x for x in (src / f"{m['key']}.md").read_text().splitlines() if x.startswith("{")]
        (out / f"{m['key']}.md").write_text("\n".join([f"# {m['key']}", f"image: {path.resolve()}", "", "## questions"]
                                                      + questions) + "\n", encoding="utf-8")
        rows.append({"key": m["key"], "id": f"{m['id']}-r1", "parent_id": m["id"], "path": str(path),
                     "file_sha256": sha256_bytes(path.read_bytes()), "redaction_boxes": boxes,
                     "instances": m["instances"], "ids": [json.loads(q)["id"] for q in questions]})
    (out / "inventory.jsonl").write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in rows))
    (out / "INSTRUCTIONS.md").write_text("""# Re-check of redacted charts and tables
For each KEY.md in this folder: VIEW the image (crop/enlarge with
/home/anbui/projects/vlm-benchmark-p3/.venv-p3/bin/python -I) and write out/KEY.json:
{"key":"F01","residual_personal":false,"items":[{"id":"<question id>","verdict":"OK"}]}
residual_personal: true if anything about an identifiable natural person (name incl. public figure or author, partial
name, face, signature, contact) is still visible. When unsure: true. Never copy a personal value into your output.
Item verdict OK only if the question is still answerable from the visible image, the listed answer is correct, and no
black box covers anything needed; otherwise WRONG, AMBIGUOUS or UNVERIFIABLE with a short "issue".
Write only into out/ and your scratch folder. No network, no git, no scripted verdicts.
""", encoding="utf-8")
    print(len(rows), "derivatives", [r["key"] for r in rows])


if __name__ == "__main__":
    charts() if sys.argv[1:] == ["charts"] else main()
