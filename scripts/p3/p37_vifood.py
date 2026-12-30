"""P3.7: finish the ViFoodLabel assessment (the images P3.6 did not audit).

    python -m scripts.p3.p37_vifood packets
Writes private/p3/p3_7/vifood/. P3.6 packets and verdicts are left as they are.
"""
import collections
import json
import re
import sys
from pathlib import Path

from .common import sha256_bytes
from .p36_newsources import NEW, words

OUT = Path("private/p3/p3_7/vifood")
BATCH = 54

EXTRA = """
## Extra for these packets (keys V###)
KIE values are publisher annotations of the label's printed text: WRONG if any character, digit, diacritic or word that
changes the content differs, items are scrambled, or printed text belonging to the field is missing. Letter case
differences are OK. For every WRONG kie item also give "proposed": the COMPLETE corrected value of that field, in the
same JSON shape, copied from what is printed (keep the source's spelling, do not tidy or translate). If part of the
field is not legible, use verdict UNVERIFIABLE instead of guessing.
For `ocr` check digits, words and diacritics of the listed words and whether whole visible text blocks are absent
("missing"); no correction is needed for `ocr`.
"""


def main() -> None:
    inv = {r["id"]: r for r in map(json.loads, (NEW / "inventory.jsonl").read_text(encoding="utf-8").splitlines())}
    done = {m["id"] for m in json.loads((NEW / "review/meta.json").read_text())}
    rest = sorted((r for r in inv.values() if r["source"] == "ViFoodLabel" and r["id"] not in done),
                  key=lambda r: sha256_bytes(f"p37|{r['id']}".encode()))
    tokens = words()
    for d in ("packets", "out"):
        (OUT / d).mkdir(parents=True, exist_ok=True)
    pool = [(r["id"], k) for r in rest for k, v in r.get("kie", {}).items() if isinstance(v, str) and re.search(r"\d", v)]
    pool = set(sorted(pool, key=lambda x: sha256_bytes(f"p37-control|{x}".encode()))[:40])
    controls, meta = {}, []
    for n, r in enumerate(rest, 1):
        key = f"V{n:03d}"
        text = [f"# {key}", f"image: {Path(r['path']).resolve()}", "", "## annotation items to audit"]
        ids = []
        for field, value in r.get("kie", {}).items():
            if value in ("", [], {}, None):
                continue
            if (r["id"], field) in pool:
                pos = [i for i, c in enumerate(value) if c.isdigit()]
                i = pos[int(sha256_bytes(key.encode())[:6], 16) % len(pos)]
                shown = value[:i] + str((int(value[i]) + 3) % 10) + value[i + 1:]
                controls[f"{r['id']}|kie:{field}"] = {"true": value, "shown": shown}
                value = shown
            ids.append(f"kie:{field}")
            text.append(json.dumps({"id": f"kie:{field}", "field": field, "value": value}, ensure_ascii=False))
        t = tokens.get(r["source_id"], [])
        ids.append("ocr")
        text += ["", f"## item id `ocr`: {len(t)} annotated words [index, text, x%, y% of top-left corner]"]
        text += [f"{i}\t{w['text']}\t{w['box_pct'][0]}\t{w['box_pct'][1]}" for i, w in enumerate(t)]
        (OUT / "packets" / f"{key}.md").write_text("\n".join(text) + "\n", encoding="utf-8")
        meta.append({"key": key, "id": r["id"], "source": "ViFoodLabel", "ids": ids})
    (OUT / "meta.json").write_text(json.dumps(meta, indent=0))
    (OUT / "control_key.json").write_text(json.dumps(controls, ensure_ascii=False, indent=0))
    base = Path("private/p3/p3_6/review/INSTRUCTIONS.md").read_text(encoding="utf-8")
    (OUT / "INSTRUCTIONS.md").write_text(base + EXTRA, encoding="utf-8")
    batches = [[m["key"] for m in meta[i:i + BATCH]] for i in range(0, len(meta), BATCH)]
    print(len(meta), "packets", len(controls), "controls", [(b[0], b[-1]) for b in batches],
          collections.Counter(inv[m["id"]].get("annotation_error") is not None for m in meta))


if __name__ == "__main__":
    {"packets": main}[sys.argv[1]]()
