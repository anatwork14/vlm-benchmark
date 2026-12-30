"""P3.7: audit packets for the HierText candidates that the first 300 did not cover.

    python -m scripts.p3.p37_english_more
Writes private/p3/p3_7/english/inventory_more.jsonl and review_more/ (keys H301 onwards).
"""
import json
import re
from pathlib import Path

from . import p37_english_packets as first
from .common import canonical_json, sha256_bytes


def main():
    seen = {json.loads(x)["id"] for x in (first.ENG / "inventory.jsonl").read_text().splitlines()}
    first.N_HIER = 10**6
    rows = sorted((r for r in first.hiertext() if r["id"] not in seen), key=lambda r: first.h("more|" + r["id"]))
    for r in rows:
        r["file_sha256"] = sha256_bytes(Path(r["path"]).read_bytes())
    (first.ENG / "inventory_more.jsonl").write_text("".join(canonical_json(r) + "\n" for r in rows), encoding="utf-8")
    rv = first.ENG / "review_more"
    for d in ("packets", "out"):
        (rv / d).mkdir(parents=True, exist_ok=True)
    planted = set(sorted((r["id"] for r in rows), key=lambda x: first.h("ctl2|" + x))[:22])
    controls, meta = {}, []
    for n, r in enumerate(rows, 301):
        key, lines = f"H{n:03d}", [x["text"] for x in r["lines"]]
        if r["id"] in planted:
            i = max(range(len(lines)), key=lambda j: (bool(re.search(r"\d", lines[j])), len(lines[j])))
            shown = first.alter(lines[i], key)
            controls[f"{r['id']}|ocr"] = {"true": lines[i], "shown": shown, "line": i}
            lines[i] = shown
        text = [f"# {key}", f"image: {Path(r['path']).resolve()}", "", "## annotation items to audit",
                f"## item id `ocr`: {len(lines)} lines [index, text]"] + [f"{i}\t{t}" for i, t in enumerate(lines)]
        (rv / "packets" / f"{key}.md").write_text("\n".join(text) + "\n", encoding="utf-8")
        meta.append({"key": key, "id": r["id"], "source": "HierText", "ids": ["ocr"]})
    (rv / "meta.json").write_text(json.dumps(meta, indent=0))
    (rv / "control_key.json").write_text(json.dumps(controls, ensure_ascii=False, indent=0))
    base = Path("private/p3/p3_6/review/INSTRUCTIONS.md").read_text(encoding="utf-8")
    (rv / "INSTRUCTIONS.md").write_text(base + first.HIER_RULES, encoding="utf-8")
    print(len(rows), "rows", meta[0]["key"], meta[-1]["key"], "controls", len(controls))


if __name__ == "__main__":
    main()
