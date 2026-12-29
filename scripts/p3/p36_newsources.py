"""P3.6: inventory, overlap screen and audit packets for the newly acquired Vietnamese sources.

    python -m scripts.p3.p36_newsources screen     # inventory + overlap-v2.1 against references and the archive
    python -m scripts.p3.p36_newsources packets    # privacy + annotation-audit packets for a ViFoodLabel selection
Everything stays under private/p3/p3_6/. Downloaded files are read as data only.
"""
import collections
import json
import re
import sys
from pathlib import Path

import pyarrow.parquet as pq

from . import screen
from .common import canonical_json, sha256_bytes
from .pilot import reference_images

WORK = Path("private/p3/p3_6")
ACQ = WORK / "acq"
NEW = WORK / "new"
ARCHIVE = next(Path("private/p3/archive").glob("p3_5-*"))
AUDIT_IMAGES = 120


def norm(s: str) -> str:
    return " ".join(re.sub(r"[^\w]+", " ", (s or "").casefold()).split())


def inventory() -> list[dict]:
    rows = []
    for f in sorted((ACQ / "vifoodlabel/processed/dataset").glob("*.json")):
        try:
            r = json.loads(f.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:  # publisher file is malformed: keep the image, no KIE, nothing repaired
            r = {"id": f.stem, "image": f"{f.stem}.jpeg", "kie": {}, "error": str(e)}
        image = ACQ / "vifoodlabel/images" / Path(r["image"]).name
        maker = norm(r["kie"].get("manufacturer"))
        product = norm(r["kie"].get("product_name"))
        rows.append({"id": f"vifoodlabel-{r['id']}", "source": "ViFoodLabel", "path": str(image),
                     "family": f"vifood:{maker}|{product}" if maker and product else f"vifood:{r['id']}",
                     "group": f"vifood-maker:{maker or r['id']}", "tasks": ["ocr"] if "error" in r else ["ocr", "kie"],
                     "annotation_error": r.get("error"),
                     "provenance": "publisher_human", "kie": r["kie"], "source_id": r["id"]})
    for split in ("dev", "test"):
        for r in pq.read_table(ACQ / f"newspaper/{split}.parquet").to_pylist():
            path = NEW / "images" / f"newspaper-{r['image_id']}.jpg"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(r["image"]["bytes"])
            issue = f"{norm(r['newspaper'])}|{r['year']}|{r['issue_number']}"
            rows.append({"id": f"newspaper-{r['image_id']}", "source": "HistoricalNewspaperOCR", "path": str(path),
                         "family": f"news:{issue}", "group": f"news-title:{norm(r['newspaper'])}", "tasks": ["ocr"],
                         "provenance": "publisher_human", "transcript": r["text"]})
    for line in (ACQ / "nrl_real/real/metadata.jsonl").read_text().splitlines():
        r = json.loads(line)
        rows.append({"id": f"nrl-{r['doc_id']}", "source": "VnOfficialScans",
                     "path": str(ACQ / "nrl_real/real" / Path(r["file_name"]).name), "family": f"nrl:{r['doc_id']}",
                     "group": f"nrl-issuer:{norm(r['issuer'])}", "tasks": ["ocr"],
                     "provenance": "publisher_stated_human_verified", "transcript": r["text"]})
    return rows


def run_screen() -> None:
    rows = inventory()
    for r in rows:
        r["file_sha256"] = sha256_bytes(Path(r["path"]).read_bytes())
    NEW.mkdir(parents=True, exist_ok=True)
    (NEW / "inventory.jsonl").write_text("".join(canonical_json(r) + "\n" for r in rows), encoding="utf-8")
    refs, _ = reference_images()
    refs = sorted(set(refs) | {str(p) for p in (ARCHIVE / "images").iterdir()})
    print(screen.run(refs, [(r["id"], r["path"]) for r in rows], NEW / "overlap.jsonl", workers=2))


def words() -> dict:
    """ViFoodLabel word tokens (text, box in percent) per image id, in the order the publisher exported them."""
    out = {}
    data = json.loads((ACQ / "vifoodlabel/label_studio/label_studio_exported_data.json").read_text(encoding="utf-8"))
    for task in data:
        key = Path(task["data"].get("image") or task["data"].get("ocr")).stem[-4:]
        boxes, texts = {}, {}
        for x in task["annotations"][0]["result"]:
            if x["type"] == "rectanglelabels":
                v = x["value"]
                boxes[x["id"]] = [round(v[k], 2) for k in ("x", "y", "width", "height")]
            elif x["type"] == "textarea":
                texts[x["id"]] = " ".join(x["value"]["text"])
        out[key] = [{"text": texts.get(i, ""), "box_pct": b} for i, b in boxes.items()]
    return out


def select(rows: list[dict], n: int) -> list[dict]:
    """Deterministic, one per dependency group before any group repeats, never more than the cap of 4."""
    rows = sorted(rows, key=lambda r: sha256_bytes(f"p36-new|{r['id']}".encode()))
    picked, per, fam = [], collections.Counter(), set()
    for limit in range(1, 5):
        for r in rows:
            if len(picked) < n and r["family"] not in fam and per[r["group"]] < limit:
                picked.append(r)
                per[r["group"]] += 1
                fam.add(r["family"])
    return picked


def packets() -> None:
    rows = [json.loads(x) for x in (NEW / "inventory.jsonl").read_text(encoding="utf-8").splitlines()]
    status = {r["canonical_document_id"]: r["status"]
              for r in map(json.loads, (NEW / "overlap.jsonl").read_text().splitlines())}
    # pages not yet screened may be audited; qualification still requires a "distinct" screen result
    ok = [r for r in rows if status.get(r["id"], "distinct") == "distinct"]
    chosen = (select([r for r in ok if r["source"] == "ViFoodLabel" and "kie" in r["tasks"]], AUDIT_IMAGES)
              + select([r for r in ok if r["source"] == "HistoricalNewspaperOCR"], 8)
              + select([r for r in ok if r["source"] == "VnOfficialScans"], 9))
    tokens = words()
    rv = NEW / "review"
    for d in ("packets", "out"):
        (rv / d).mkdir(parents=True, exist_ok=True)
    pool = [(r["id"], k) for r in chosen for k, v in r.get("kie", {}).items()
            if isinstance(v, str) and re.search(r"\d", v)]
    pool = sorted(pool, key=lambda x: sha256_bytes(f"p36-control|{x}".encode()))[:16]
    controls, meta = {}, []
    for n, r in enumerate(chosen, 1):
        key = f"N{n:03d}"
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
        if r["source"] == "ViFoodLabel":
            t = tokens.get(r["source_id"], [])
            ids.append("ocr")
            text += ["", f"## item id `ocr`: {len(t)} annotated words [index, text, x%, y% of top-left corner]"]
            text += [f"{i}\t{w['text']}\t{w['box_pct'][0]}\t{w['box_pct'][1]}" for i, w in enumerate(t)]
        else:
            ids.append("ocr")
            text += ["", "## item id `ocr`: page transcript", "```", r["transcript"], "```"]
        (rv / "packets" / f"{key}.md").write_text("\n".join(text) + "\n", encoding="utf-8")
        meta.append({"key": key, "id": r["id"], "source": r["source"], "ids": ids})
    (rv / "meta.json").write_text(json.dumps(meta, indent=0))
    (rv / "control_key.json").write_text(json.dumps(controls, ensure_ascii=False, indent=0))
    base = (WORK / "review/INSTRUCTIONS.md").read_text(encoding="utf-8")
    base += """
## Extra for these packets (keys N###)
KIE values are publisher annotations of the label's printed text: WRONG if any character, digit, diacritic or word that
changes the content differs, or printed text belonging to the field is missing. Letter case differences are OK.
For `ocr` on photos: check digits, words and diacritics of the listed words and whether whole visible text blocks are
absent ("missing"). For a page transcript: compare the whole page; report wrong or missing passages by position.
"""
    (rv / "INSTRUCTIONS.md").write_text(base, encoding="utf-8")
    print(collections.Counter(m["source"] for m in meta), "controls", len(controls),
          "word lists missing", sum(1 for r in chosen if r["source"] == "ViFoodLabel" and not tokens.get(r["source_id"])))


if __name__ == "__main__":
    {"screen": run_screen, "packets": packets}[sys.argv[1]]()
