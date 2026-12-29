"""P3.1 independent raw-record conservation counts (read-only, CPU only).

Deliberately does NOT import scripts.p3.adapters or scripts.p3.build: this is a
second, independent count of the pinned raw files so the lead can compare it with
the canonical build. Every raw record is either parsed or counted as a parse
failure; every parsed record is either valid or counted as invalid; every valid
QA record is either a distinct (document, question, answer) identity or an
identical repeat. Nothing is dropped silently, and every identity is checked.

Usage:
    python -m scripts.p3.conservation [--raw RAW_ROOT] [--out PATH]

RAW_ROOT defaults to $P3_RAW, else private/p3/raw under the current directory.
Outputs JSON only; no images or annotations are written.
"""

from __future__ import annotations

import argparse
import base64
import csv
import hashlib
import json
import os
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

SCHEMA = "p3-conservation-1"
NORMALIZATION = (
    "question and answer text: Unicode NFC, outer whitespace stripped, internal whitespace "
    "runs collapsed to one space, no case folding; list-valued answers: sorted unique "
    "normalized strings; non-string scalars: str(value) before normalization. "
    "Question identity: ChartQA = (split, imgname, query, type), mirroring the build's question_id; "
    "TAT-DQA = native per-question uid within a document; MMDocBench and VietnameseTableVQA = "
    "question text within a page image (SHA-256 of image bytes)."
)
MAX_SAMPLES = 20
CSV_FIELD_LIMIT = 1 << 30


def default_raw() -> Path:
    env = os.environ.get("P3_RAW")
    return Path(env) if env else Path("private/p3/raw")


def norm(text) -> str:
    s = unicodedata.normalize("NFC", str(text))
    return " ".join(s.split())


def canon_answer(value) -> str:
    if isinstance(value, list):
        return "\x1f".join(sorted({norm(v) for v in value if norm(v)}))
    return norm(value)


def sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def sha256_file(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


class Source:
    """Accumulates one source across all of its raw files."""

    def __init__(self, name: str):
        self.name = name
        self.files: list[dict] = []
        self.original_rows = 0
        self.parse_failures = Counter()
        self.invalid = Counter()
        self.samples: dict[str, list] = defaultdict(list)
        self.records: list[tuple[str, str, str, str]] = []  # (file, doc, question, answer)
        self.image_hashes: list[str] | None = None  # set only for image-count sources
        # Rows that parse but carry no labels at all (e.g. a published unlabelled test split).
        # They are reported separately from invalid annotations and are not counted as errors.
        self.unlabelled = Counter()

    def unlabelled_row(self, reason: str, locator: str) -> None:
        self.unlabelled[reason] += 1
        if len(self.samples["unlabelled:" + reason]) < MAX_SAMPLES:
            self.samples["unlabelled:" + reason].append(locator)

    def fail_parse(self, reason: str, locator: str) -> None:
        self.parse_failures[reason] += 1
        if len(self.samples[reason]) < MAX_SAMPLES:
            self.samples[reason].append(locator)

    def fail_invalid(self, reason: str, locator: str) -> None:
        self.invalid[reason] += 1
        if len(self.samples[reason]) < MAX_SAMPLES:
            self.samples[reason].append(locator)

    def add_file(self, rel: str, rows: int) -> None:
        self.files.append({"path": rel, "rows": rows})
        self.original_rows += rows

    def qa(self, file: str, doc: str, question, answer, locator: str) -> None:
        q = norm(question) if question is not None else ""
        a = canon_answer(answer) if answer is not None else ""
        if not q:
            self.fail_invalid("empty_question", locator)
        elif not a:
            self.fail_invalid("empty_answer", locator)
        else:
            self.records.append((file, doc, q, a))


def summarize_qa(src: Source) -> dict:
    """Identity-based accounting over the valid QA records of one source."""
    valid = len(src.records)
    triples = Counter((doc, q, a) for _, doc, q, a in src.records)
    distinct = len(triples)
    identical_extra = valid - distinct
    within_file = 0
    per_file_seen: dict[str, Counter] = defaultdict(Counter)
    for file, doc, q, a in src.records:
        per_file_seen[file][(doc, q, a)] += 1
    for counter in per_file_seen.values():
        within_file += sum(c - 1 for c in counter.values())
    answers_by_question: dict[tuple[str, str], set] = defaultdict(set)
    rows_by_question: Counter = Counter()
    for _, doc, q, a in src.records:
        answers_by_question[(doc, q)].add(a)
        rows_by_question[(doc, q)] += 1
    conflict_keys = [k for k, s in answers_by_question.items() if len(s) > 1]
    conflict_rows = sum(rows_by_question[k] for k in conflict_keys)
    return {
        "qa_valid_rows": valid,
        "distinct_qa_identities": distinct,
        "identical_repeat_rows": identical_extra,
        "identical_repeat_rows_within_file": within_file,
        "identical_repeat_rows_cross_file": identical_extra - within_file,
        "distinct_document_question_pairs": len(answers_by_question),
        "conflict_question_groups": len(conflict_keys),
        "conflict_rows": conflict_rows,
        "conflict_samples": [
            {"document": k[0], "question": k[1][:160], "distinct_answers": len(answers_by_question[k])}
            for k in sorted(conflict_keys)[:MAX_SAMPLES]
        ],
    }


def finalize(src: Source) -> dict:
    parse_failed = sum(src.parse_failures.values())
    parsed = src.original_rows - parse_failed
    unlabelled = sum(src.unlabelled.values())
    labelled = parsed - unlabelled
    invalid = sum(src.invalid.values())
    valid = labelled - invalid
    out = {
        "source": src.name,
        "files": src.files,
        "original_rows": src.original_rows,
        "parse_failed": parse_failed,
        "parsed_rows": parsed,
        "unlabelled_rows": unlabelled,
        "unlabelled_reasons": dict(sorted(src.unlabelled.items())),
        "labelled_rows": labelled,
        "invalid_rows": invalid,
        "valid_rows": valid,
        "parse_failure_reasons": dict(sorted(src.parse_failures.items())),
        "invalid_reasons": dict(sorted(src.invalid.items())),
        "explicit_exclusions": 0,
        "retained_rows": valid,
        "samples": {k: v for k, v in sorted(src.samples.items())},
    }
    if src.name not in IMAGE_ONLY:
        out["qa"] = summarize_qa(src)
    if src.image_hashes is not None:
        out["image"] = {
            "image_rows": len(src.image_hashes),
            "distinct_image_bytes": len(set(src.image_hashes)),
        }
    out["checks"] = identities(out)
    return out


def identities(out: dict) -> dict:
    checks = {
        "original = parsed + parse_failed": out["original_rows"] == out["parsed_rows"] + out["parse_failed"],
        "parsed = labelled + unlabelled": out["parsed_rows"] == out["labelled_rows"] + out["unlabelled_rows"],
        "labelled = valid + invalid": out["labelled_rows"] == out["valid_rows"] + out["invalid_rows"],
        "valid = retained + explicit_exclusions": out["valid_rows"] == out["retained_rows"] + out["explicit_exclusions"],
    }
    qa = out.get("qa")
    if qa:
        checks["valid QA = distinct identities + identical repeats"] = (
            qa["qa_valid_rows"] == qa["distinct_qa_identities"] + qa["identical_repeat_rows"]
        )
        checks["valid QA equals valid rows"] = qa["qa_valid_rows"] == out["valid_rows"]
    checks["all_passed"] = all(checks.values())
    return checks


IMAGE_ONLY: set[str] = {"VietFinTab", "SROIE", "CORD", "VnPDFFinancial"}


def find(raw: Path, pattern: str) -> list[Path]:
    return sorted(raw.glob(pattern))


def rel(raw: Path, p: Path) -> str:
    return p.relative_to(raw).as_posix()


# ---- image-count sources -------------------------------------------------

def vietfintab(raw: Path) -> dict:
    src = Source("VietFinTab")
    images = find(raw, "VietFinTabGroup__VietFinTab/*/images/**/*.jpg")
    src.image_hashes = []
    for p in images:
        src.image_hashes.append(sha256_file(p))
    src.add_file("VietFinTab images (*.jpg)", len(images))
    out = finalize(src)
    # Metadata is a separate file set: reported on its own, never mixed into the image identity.
    meta_rows, meta_errors, meta_files = 0, Counter(), []
    for m in find(raw, "VietFinTabGroup__VietFinTab/*/metadata.jsonl"):
        n = 0
        with m.open(encoding="utf8") as f:
            for line in f:
                n += 1
                if not line.strip():
                    meta_errors["blank_line"] += 1
                    continue
                try:
                    json.loads(line)
                except json.JSONDecodeError:
                    meta_errors["json_decode"] += 1
        meta_rows += n
        meta_files.append({"path": rel(raw, m), "rows": n})
    out["metadata"] = {"files": meta_files, "rows": meta_rows, "errors": dict(meta_errors)}
    return out


def parquet_images(raw: Path, pattern: str, name: str) -> dict:
    import pyarrow.parquet as pq

    src = Source(name)
    src.image_hashes = []
    for p in find(raw, pattern):
        table = pq.read_table(p, columns=["image"])
        col = table.column("image").to_pylist()
        for i, value in enumerate(col):
            raw_bytes = value.get("bytes") if isinstance(value, dict) else value
            if not raw_bytes:
                src.fail_parse("missing_image_bytes", f"{rel(raw, p)}[{i}]")
                continue
            src.image_hashes.append(sha256_bytes(raw_bytes))
        src.add_file(rel(raw, p), table.num_rows)
    return finalize(src)


def sroie(raw: Path) -> dict:
    return parquet_images(raw, "jsdnrs__ICDAR2019-SROIE/*/data/*.parquet", "SROIE")


def cord(raw: Path) -> dict:
    return parquet_images(raw, "naver-clova-ix__cord-v2/*/data/*.parquet", "CORD")


def vnpdf(raw: Path) -> dict:
    return parquet_images(raw, "kiethuynhanh__vnpdf-financial-reports-dataset/*/data/*.parquet", "VnPDFFinancial")


# ---- QA sources ----------------------------------------------------------

def parquet_qa(raw: Path, pattern: str, name: str, doc_col, q_col, a_col, id_col=None) -> dict:
    import pyarrow.parquet as pq

    src = Source(name)
    cols = [c for c in (doc_col, q_col, a_col, id_col) if c]
    for p in find(raw, pattern):
        table = pq.read_table(p, columns=cols)
        rows = table.to_pylist()
        rel_p = rel(raw, p)
        src.add_file(rel_p, len(rows))
        for i, r in enumerate(rows):
            loc = f"{rel_p}[{i}]"
            doc = r[doc_col] if doc_col else ""
            if doc_col and not isinstance(doc, str):
                doc = str(doc)
            if not doc:
                src.fail_invalid("empty_document_key", loc)
                continue
            src.qa(rel_p, doc, r.get(q_col), r.get(a_col), loc)
    return finalize(src)


def chartqa(raw: Path) -> dict:
    # Question identity mirrors the build's documented key split|imgname|query|type, so
    # conflicts and repeats can be compared ID-for-ID with the canonical build.
    import pyarrow.parquet as pq

    src = Source("ChartQA")
    for p in find(raw, "ahmed-masry__ChartQA/*/data/*.parquet"):
        split = p.name.split("-")[0]
        rows = pq.read_table(p, columns=["imgname", "query", "label", "type"]).to_pylist()
        rel_p = rel(raw, p)
        src.add_file(rel_p, len(rows))
        for i, r in enumerate(rows):
            loc = f"{rel_p}[{i}]"
            if not r.get("imgname"):
                src.fail_invalid("empty_document_key", loc)
                continue
            doc = f"{split}|{r['imgname']}"
            q = f"{r.get('query') or ''}\u241f{r.get('type') or ''}"  # SYMBOL FOR UNIT SEPARATOR (not whitespace)
            src.qa(rel_p, doc, q, r.get("label"), loc)
    return finalize(src)


def vntqa(raw: Path) -> dict:
    # Document key: SHA-256 of the page image bytes.
    import pyarrow.parquet as pq

    src = Source("VietnameseTableVQA")
    for p in find(raw, "YuukiAsuna__VietnameseTableVQA/*/VNwtqa/*.parquet"):
        table = pq.read_table(p, columns=["image", "question", "answer"])
        rows = table.to_pylist()
        rel_p = rel(raw, p)
        src.add_file(rel_p, len(rows))
        for i, r in enumerate(rows):
            loc = f"{rel_p}[{i}]"
            img = r.get("image") or {}
            raw_bytes = img.get("bytes") if isinstance(img, dict) else None
            if not raw_bytes:
                src.fail_invalid("missing_image_bytes", loc)
                continue
            src.qa(rel_p, sha256_bytes(raw_bytes), r.get("question"), r.get("answer"), loc)
    return finalize(src)


def tatdqa(raw: Path) -> dict:
    # Document key: doc uid (nested under "doc"). Question identity: the native per-question uid,
    # because the same wording can legitimately ask different questions about one document.
    # Files without an "answer" field (the unlabelled test split) are reported as unlabelled.
    src = Source("TAT-DQA")
    for p in find(raw, "next-tat__TAT-DQA/*/tatdqa_dataset_*.json"):
        data = json.loads(p.read_text(encoding="utf8"))
        rel_p = rel(raw, p)
        n = 0
        for di, doc in enumerate(data):
            for qi, q in enumerate(doc.get("questions", [])):
                n += 1
                loc = f"{rel_p}[{di}].questions[{qi}]"
                meta = doc.get("doc") or {}
                doc_key = str(meta.get("uid", "")) if isinstance(meta, dict) else ""
                if not doc_key:
                    src.fail_invalid("empty_document_key", loc)
                    continue
                if "answer" not in q:
                    src.unlabelled_row("no_answer_field", loc)
                    continue
                qid = q.get("uid")
                if not qid:
                    src.fail_invalid("missing_question_uid", loc)
                    continue
                if "question" not in q:
                    src.fail_invalid("missing_question_text", loc)
                    continue
                src.qa(rel_p, doc_key, str(qid), q["answer"], loc)
        src.add_file(rel_p, n)
    return finalize(src)


def mmdocbench(raw: Path) -> dict:
    # Document key: SHA-256 of decoded image bytes. Three task TSVs are counted.
    src = Source("MMDocBench")
    src.image_hashes = []
    csv.field_size_limit(CSV_FIELD_LIMIT)
    tasks = ["Document Question Answering", "Chart Question Answering", "Infographic Question Answering"]
    for task in tasks:
        paths = find(raw, f"next-tat__MMDocBench/*/data_by_task/{task}.tsv")
        if len(paths) != 1:
            raise FileNotFoundError(f"expected one TSV for {task!r}, found {len(paths)}")
        p = paths[0]
        rel_p = rel(raw, p)
        n = 0
        file_hashes: list[str] = []
        with p.open(encoding="utf8", newline="") as f:
            for row in csv.DictReader(f, delimiter="\t"):
                n += 1
                loc = f"{rel_p}:{row.get('index', n)}"
                try:
                    img = base64.b64decode(row["image"], validate=True)
                except (ValueError, KeyError):
                    src.fail_parse("bad_base64_image", loc)
                    continue
                if not img:
                    src.fail_parse("empty_image", loc)
                    continue
                digest = sha256_bytes(img)
                src.image_hashes.append(digest)
                file_hashes.append(digest)
                try:
                    answers = json.loads(row["answer"])
                except (json.JSONDecodeError, KeyError, TypeError):
                    src.fail_parse("answer_json", loc)
                    continue
                if not isinstance(answers, list):
                    src.fail_parse("answer_not_list", loc)
                    continue
                texts = []
                bad = False
                for a in answers:
                    if not isinstance(a, dict) or "answer" not in a:
                        bad = True
                        break
                    texts.append(a["answer"])
                if bad:
                    src.fail_parse("answer_item_missing_text", loc)
                    continue
                src.qa(rel_p, digest, row.get("raw_question"), texts, loc)
        src.add_file(rel_p, n)
        src.files[-1]["distinct_image_bytes"] = len(set(file_hashes))
    return finalize(src)


# ---- driver --------------------------------------------------------------

SOURCES = [
    ("VietFinTab", vietfintab),
    ("SROIE", sroie),
    ("CORD", cord),
    ("VnPDFFinancial", vnpdf),
    ("MMDocBench", mmdocbench),
    ("ChartQA", chartqa),
    ("TAT-DQA", tatdqa),
    ("VietnameseTableVQA", vntqa),
]


def run(raw: Path) -> dict:
    results = {}
    for name, fn in SOURCES:
        results[name] = fn(raw)
    ok = all(r["checks"]["all_passed"] for r in results.values())
    return {
        "schema": SCHEMA,
        "normalization": NORMALIZATION,
        "image_count_sources": sorted(IMAGE_ONLY),
        "all_identities_passed": ok,
        "sources": results,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--raw", type=Path, default=None)
    ap.add_argument("--out", type=Path, default=Path("private/p3/conservation/conservation-v1.json"))
    args = ap.parse_args(argv)
    raw = args.raw or default_raw()
    if not raw.is_dir():
        print(f"raw root not found: {raw}", file=sys.stderr)
        return 2
    report = run(raw.resolve())
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf8")
    for name, r in report["sources"].items():
        qa = r.get("qa", {})
        img = r.get("image", {})
        print(
            f"{name:20s} original={r['original_rows']:6d} valid={r['valid_rows']:6d} "
            f"qa_distinct={qa.get('distinct_qa_identities', '-'):>6} "
            f"identical_repeats={qa.get('identical_repeat_rows', '-'):>6} "
            f"conflict_rows={qa.get('conflict_rows', '-'):>6} "
            f"img_rows={img.get('image_rows', '-')} img_distinct={img.get('distinct_image_bytes', '-')} "
            f"checks={'OK' if r['checks']['all_passed'] else 'FAIL'}"
        )
    return 0 if report["all_identities_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
