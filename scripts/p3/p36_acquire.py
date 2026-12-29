"""P3.6: fetch three publisher-licensed Vietnamese sources into private/p3/p3_6/acq (never committed).

    python -I scripts/p3/p36_acquire.py
ViFoodLabel (CC BY-NC 4.0, Mendeley v97x4ys84h/1), GiangLuu historical newspaper OCR (CC BY-NC 4.0, pinned
revision) and the `real` subset of nrl-ai/vn-ocr-documents-eval (public-domain claim, pinned revision).
Downloads are data only: nothing fetched is executed. Publisher hashes are checked where given.
"""
import hashlib
import json
import sys
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path, PurePosixPath

OUT = Path("private/p3/p3_6/acq")
UA = {"User-Agent": "research-dataset-client/1.0"}
MD = "https://data.mendeley.com/public-api/datasets/v97x4ys84h"
HF = "https://huggingface.co"
PINS = {"GiangLuu/historical-vietnamese-newspaper-ocr": "4827699d959555da14e7bce01da5ccf5cb237582",
        "nrl-ai/vn-ocr-documents-eval": "36f3060fd7628937c77c1b1e2a95892f24f562e0"}


def get(url: str) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
        return r.read()


def save(url: str, path: Path, sha: str | None = None) -> dict:
    if not path.exists() or (sha and hashlib.sha256(path.read_bytes()).hexdigest() != sha):
        data = get(url)
        if sha and hashlib.sha256(data).hexdigest() != sha:
            raise ValueError(f"hash mismatch for {path.name}")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    data = path.read_bytes()
    return {"path": str(path.relative_to(OUT)), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
            "publisher_hash_checked": bool(sha), "url": url}


def main():
    jobs = []
    folders = {f["id"]: f for f in json.loads(get(f"{MD}/folders/1"))}
    for fid in ["root", *folders]:
        parts, at = [], fid
        while at in folders:
            parts.insert(0, PurePosixPath(folders[at]["name"]).name)
            at = folders[at].get("parent_id")
        for f in json.loads(get(f"{MD}/files?folder_id={fid}&version=1")):
            path = OUT / "vifoodlabel" / Path(*parts, PurePosixPath(f["filename"]).name)
            jobs.append((f["content_details"]["download_url"], path, f["content_details"]["sha256_hash"]))
    for repo, rev in PINS.items():
        info = json.loads(get(f"{HF}/api/datasets/{repo}/revision/{rev}"))
        name = "newspaper" if "newspaper" in repo else "nrl_real"
        for s in info["siblings"]:
            f = s["rfilename"]
            if ".." in f or f.startswith("/") or (name == "nrl_real" and "/" in f and not f.startswith("real/")):
                continue
            jobs.append((f"{HF}/datasets/{repo}/resolve/{rev}/{urllib.parse.quote(f)}", OUT / name / f, None))
    with ThreadPoolExecutor(6) as ex:
        done = list(ex.map(lambda j: save(*j), jobs))
    (OUT / "acquisition_receipt.json").write_text(json.dumps(sorted(done, key=lambda r: r["path"]), indent=0))
    for name in ("vifoodlabel", "newspaper", "nrl_real"):
        x = [r for r in done if r["path"].startswith(name)]
        print(name, len(x), "files", sum(r["bytes"] for r in x), "bytes")


if __name__ == "__main__":
    sys.exit(main())
