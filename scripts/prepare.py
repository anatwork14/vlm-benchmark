"""Build private source-native review packets. No model calls or publication."""

import base64
import csv
import io
import json
import os
import shutil
import subprocess
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path

import pyarrow.parquet as pq
from PIL import Image

from docfaith.demo import write
from docfaith.evaluate import check_box
from docfaith.metrics import parse

ROOT = Path("private/p1")
CACHE = ROOT / "cache"
CONFIG = json.loads(Path("configs/vietfin.json").read_text())
SROIE = "bffe40c26759f3376ec2b3ae9031dbba54cd587c"
MM = "07a46c30261543695a23d062be4d99a08e4179f8"
VI = CONFIG["revision"]
HOST = "https://huggingface.co/datasets/"
SOURCES = {
    "sroie.parquet": (
        f"jsdnrs/ICDAR2019-SROIE/resolve/{SROIE}/data/test-00000-of-00001.parquet",
        "04f8f31b45944cc6e6459a7a95c851a721fc93ffec0a5c29ece9ded734a684c2",
    ),
    "vqa.tsv": (
        f"next-tat/MMDocBench/resolve/{MM}/data_by_task/Document%20Question%20Answering.tsv",
        "56143a6395c89fd5d181a349b5c4ab12feae5b7e1859950de65dcb3d0a9aceed",
    ),
}


def digest(path):
    with path.open("rb") as f:
        import hashlib

        return hashlib.file_digest(f, "sha256").hexdigest()


def fetch(job):
    name, (remote, expected) = job
    target = CACHE / name
    if target.is_file() and digest(target) == expected:
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(target.suffix + ".part")
    subprocess.run(
        [
            "curl",
            "-fsSL",
            "--proto",
            "=https",
            "--proto-redir",
            "=https",
            "--retry",
            "3",
            "--connect-timeout",
            "25",
            "--max-time",
            "1200",
            "--max-filesize",
            "300000000",
            "-o",
            str(tmp),
            HOST + remote,
        ],
        check=True,
    )
    if digest(tmp) != expected:
        raise ValueError("checksum mismatch: " + name)
    tmp.replace(target)


def assets():
    jobs = dict(SOURCES)
    for name, h in CONFIG["files"].items():
        jobs["vietfin/" + name] = (f"VietFinTabGroup/VietFinTab/resolve/{VI}/{name}", h)
    if len(jobs) != 202:
        raise ValueError("expected 202 pinned files")
    return jobs


def inspect_image(raw):
    with Image.open(io.BytesIO(raw)) as im:
        im.load()
        return (
            im.size,
            im.format,
            sha256(str(im.size).encode() + im.convert("RGB").tobytes()).hexdigest(),
        )


def inspect_boxes(items, size):
    return not (
        not items
        or any(
            not isinstance(x["text"], str)
            or not x["text"].strip()
            or not check_box(x["bbox"], *size)
            for x in items
        )
    )


def vietfin():
    for key in CONFIG["ids"]:
        base = CACHE / "vietfin"
        ann = parse((base / f"contents/{key}.json").read_text(encoding="utf8"))["ocr"]
        yield (
            key,
            (base / f"images/{key}.jpg").read_bytes(),
            {"regions": ann, "issuer": key.split("/")[0]},
        )


def sroie():
    p = pq.ParquetFile(CACHE / "sroie.parquet")
    for batch in p.iter_batches(8):
        for x in batch.to_pylist():
            regions = [
                {"text": t, "bbox": b}
                for t, b in zip(x["words"], x["bboxes"], strict=True)
            ]
            yield (
                x["key"],
                x["image"]["bytes"],
                {
                    "regions": regions,
                    "entities": x["entities"],
                    "size": x["image_size"],
                },
            )


def mmdoc():
    csv.field_size_limit(32 * 1024 * 1024)
    with (CACHE / "vqa.tsv").open(encoding="utf8", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            yield (
                row["index"],
                base64.b64decode(row["image"], validate=True),
                {"question": row["raw_question"], "answers": parse(row["answer"])},
            )


def build(folder):
    folder.mkdir(parents=True, exist_ok=True)
    report = {"state": "REVIEW_REQUIRED", "approved_for_inference": 0, "sources": {}}
    seen = set()
    for src, rev, iterator, n in [
        ("vietfin", VI, vietfin, 100),
        ("sroie", SROIE, sroie, 361),
        ("mmdoc", MM, mmdoc, 827),
    ]:
        dst = folder / src
        dst.mkdir(exist_ok=True)
        counts = Counter()
        unique = set()
        ids = set()
        candidates = []
        rejected = []
        for key, raw, labels in iterator():
            if key in ids:
                raise ValueError("duplicate source ID")
            ids.add(key)
            size, fmt, pixel = inspect_image(raw)
            unique.add(pixel)
            reason = None
            if src != "mmdoc" and not inspect_boxes(labels["regions"], size):
                reason = "invalid_or_empty_region"
            elif src == "sroie" and (
                size != (labels["size"]["width"], labels["size"]["height"])
                or not all(
                    labels["entities"].get(f)
                    for f in ("company", "address", "date", "total")
                )
            ):
                reason = "missing_entity_or_size_mismatch"
            elif src == "mmdoc" and (
                not labels["question"]
                or not labels["answers"]
                or not all(a.get("answer") and a.get("bbox") for a in labels["answers"])
            ):
                reason = "incomplete_qa"
            if reason:
                counts[reason] += 1
                rejected.append({"key": key, "reason": reason})
                continue
            if pixel in seen:
                counts["repeated_image"] += 1
                continue
            seen.add(pixel)
            candidates.append(
                (sha256(("p1/" + key).encode()).hexdigest(), key, pixel, fmt, labels)
            )
        if len(ids) != n:
            raise ValueError(f"{src}: expected {n} rows, found {len(ids)}")
        selection = {x[1]: x for x in sorted(candidates)[:100]}
        rows = []
        for key, raw, _ in iterator():
            if key not in selection:
                continue
            uid, _, pixel, fmt, labels = selection[key]
            name = (
                uid
                + {"PNG": ".png", "JPEG": ".jpg", "TIFF": ".tif", "WEBP": ".webp"}[fmt]
            )
            (dst / name).write_bytes(raw)
            rows.append(
                {
                    "id": uid,
                    "source": src,
                    "revision": rev,
                    "source_id": key,
                    "image": name,
                    "image_sha256": sha256(raw).hexdigest(),
                    "pixel_sha256": pixel,
                    "annotation": labels,
                    "pii_status": "unknown",
                    "language_status": "unverified",
                    "review": "pending",
                }
            )
        write(dst / "review.jsonl", sorted(rows, key=lambda r: r["id"]))
        write(dst / "excluded.jsonl", rejected)
        report["sources"][src] = {
            "rows_scanned": n,
            "unique_images": len(unique),
            "staged": len(rows),
            "flags": dict(counts),
            "review_sha256": digest(dst / "review.jsonl"),
        }
    (folder / "status.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


def main():
    os.umask(0o077)
    ROOT.mkdir(parents=True, exist_ok=True)
    jobs = assets()
    needed = sum(
        250_000_000 if k in SOURCES else 1_500_000
        for k in jobs
        if not (CACHE / k).exists()
    )
    if shutil.disk_usage(ROOT).free < needed + 600_000_000:
        raise OSError("insufficient disk space")
    print("Verifying 202 pinned files. Downloads are cached.", flush=True)
    with ThreadPoolExecutor(6) as pool:
        list(pool.map(fetch, jobs.items()))
    dest = ROOT / "review-v1"
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        stage = Path(tmp) / "batch"
        report = build(stage)
        if dest.exists():

            def inventory(d):
                return {
                    p.relative_to(d): digest(p) for p in d.rglob("*") if p.is_file()
                }

            if inventory(stage) != inventory(dest):
                raise ValueError(
                    "existing review differs, preserved both cache and original review directory"
                )
        else:
            stage.rename(dest)
    print(json.dumps(report, indent=2))
    print(dest / "status.json")
    if any(x["staged"] != 100 for x in report["sources"].values()):
        raise SystemExit("incomplete staging, inspect flags")


if __name__ == "__main__":
    main()
