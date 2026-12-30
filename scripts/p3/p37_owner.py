"""P3.7: the package a project owner screens against, and the checks applied to what they send back.

    python -m scripts.p3.p37_owner package     # candidate images + ids under private/p3/p3_7/owner_package
    python -m scripts.p3.p37_owner verify      # check results in private/p3/p3_7/owner_results

The owner runs `scripts.p3.screen owner` and `scripts.p3.exclusions export` on their own data. We never open it.
A result counts only if it passes every check here; a missing or failing result stays NOT_RECEIVED / REJECTED.
No signature scheme exists: authenticity rests on the owner handing over the files and manifest digests themselves.
"""
import json
import os
import sys
from pathlib import Path

from . import exclusions, overlap
from .common import canonical_json, read_json, read_jsonl, sha256_bytes

WORK = Path("private/p3/p3_7")
PACKAGE = WORK / "owner_package"
RESULTS = WORK / "owner_results"
PROJECTS = ("BIND-Natural", "BIND-v14-eval", "SCOPE", "STARLIGHT-Bench", "STARLIGHT-TEMPO", "STARLIGHT-confirm", "ORBIT")
ARCHIVE = next(Path("private/p3/archive").glob("p3_5-*"))
INVENTORIES = [Path("private/p3/p3_6/new/inventory.jsonl"), WORK / "english/inventory.jsonl", WORK / "english/inventory_more.jsonl",
               WORK / "redacted/inventory.jsonl", WORK / "derivatives/v1/inventory.jsonl"]


def candidates() -> dict[str, Path]:
    """Every image that could enter a population: the archived candidate and all later acquisitions."""
    out = {d["canonical_document_id"]: ARCHIVE / d["image_path"]
           for d in read_jsonl(ARCHIVE / "documents.jsonl")}
    for inv in INVENTORIES:
        if inv.exists():
            out.update({r["id"]: Path(r["path"]) for r in read_jsonl(inv)})
    return out


def package() -> None:
    images = candidates()
    (PACKAGE / "images").mkdir(parents=True, exist_ok=True)
    rows = []
    for cid, src in sorted(images.items()):
        dst = PACKAGE / "images" / f"{cid}{src.suffix.lower()}"
        if not dst.exists():
            os.link(src, dst)
        rows.append({"canonical_document_id": cid, "image_path": f"images/{dst.name}",
                     "file_sha256": sha256_bytes(dst.read_bytes())})
    (PACKAGE / "documents.jsonl").write_text("".join(canonical_json(r) + "\n" for r in rows), encoding="utf-8")
    ids = [r["canonical_document_id"] for r in rows]
    (PACKAGE / "candidate_ids.txt").write_text("\n".join(ids) + "\n", encoding="utf-8")
    info = {"candidates": len(ids), "candidate_list_sha256": sha256_bytes("\n".join(ids).encode()),
            "documents_sha256": sha256_bytes((PACKAGE / "documents.jsonl").read_bytes()),
            "detector": overlap.VERSION, "detector_config_sha256": detector_config()}
    (PACKAGE / "PACKAGE.json").write_text(json.dumps(info, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(info))


def detector_config() -> str:
    """The digest screen.run stamps on its output (version, thresholds, detector code)."""
    return sha256_bytes(canonical_json({"version": overlap.VERSION, "t": overlap.load_thresholds(),
                                        "code": sha256_bytes(Path(overlap.__file__).read_bytes())}).encode())


def check(project: str, folder: Path, ids: list[str], config: str) -> dict:
    screen = folder / f"{project}.screen.jsonl"
    manifest = folder / f"{project}.screen.manifest.json"
    if not screen.exists() or not manifest.exists():
        return {"state": "NOT_RECEIVED", "held": [], "problems": []}
    m, rows, problems = read_json(manifest), read_jsonl(screen), []
    want = {"protocol": "owner-screen-v2", "project": project, "config": config,
            "results_sha256": sha256_bytes(screen.read_bytes()),
            "candidate_list_sha256": sha256_bytes("\n".join(sorted(ids)).encode())}
    problems += [f"manifest {k} does not match" for k, v in want.items() if m.get(k) != v]
    if {r["canonical_document_id"] for r in rows} != set(ids) or len(rows) != len(ids):
        problems.append("results do not cover each candidate exactly once")
    if m.get("unreadable_references"):
        problems.append("owner reference files were unreadable")
    if not m.get("references"):
        problems.append("no reference images were screened")
    exact = folder / f"{project}.jsonl"
    if exact.exists():
        try:
            exclusions.load(exact)
        except ValueError as e:
            problems.append(f"identifier export rejected: {e}")
    if problems:
        return {"state": "REJECTED", "held": [], "problems": problems}
    return {"state": "COMPLETE" if m.get("owner_declares_complete") else "PARTIAL",
            "held": sorted(r["canonical_document_id"] for r in rows if r["status"] != "distinct"),
            "problems": [], "excluded_populations": m.get("excluded_populations"),
            "manifest_sha256": sha256_bytes(manifest.read_bytes())}


def verify(folder: Path = RESULTS) -> dict:
    ids = [x for x in (PACKAGE / "candidate_ids.txt").read_text().split("\n") if x]
    return {p: check(p, folder, ids, detector_config()) for p in PROJECTS}


if __name__ == "__main__":
    if sys.argv[1] == "package":
        package()
    else:
        print(json.dumps(verify(), indent=1))
