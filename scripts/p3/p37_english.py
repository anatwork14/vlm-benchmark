"""P3.7: English KIE and OCR replacements for SROIE.

    python -I scripts/p3/p37_english.py
VRDU ad-buy forms (Google Research; CC BY 4.0 stated in Google's research blog, no LICENSE file in the repository) and
the HierText validation split (CC BY-SA 4.0; images from Open Images, listed there as CC BY 2.0).
Downloads go to private/p3/p3_7/english/acq and are read as data only.
"""
import hashlib
import json
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path, PurePosixPath

OUT = Path("private/p3/p3_7/english/acq")
UA = {"User-Agent": "research-dataset-client/1.0"}
VRDU_REV = "04a4df7ac5cc694e51c48115c03fe428f0e240cc"
HIER_REV = "70b6620b2b112597d8219e11eee9773a1403827c"
VRDU = f"https://raw.githubusercontent.com/google-research-datasets/vrdu/{VRDU_REV}"
HIER = f"https://raw.githubusercontent.com/google-research-datasets/hiertext/{HIER_REV}"


def save(url: str, path: Path, size: int | None = None) -> dict:
    if not path.exists() or (size and path.stat().st_size != size):
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_name(path.name + ".part")
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r, part.open("wb") as f:
            while chunk := r.read(1 << 20):
                f.write(chunk)
        if size and part.stat().st_size != size:
            raise ValueError(f"size mismatch for {path.name}")
        part.rename(path)
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return {"path": str(path.relative_to(OUT)), "bytes": path.stat().st_size, "sha256": h.hexdigest(), "url": url}


def main():
    req = urllib.request.Request(
        f"https://api.github.com/repos/google-research-datasets/vrdu/git/trees/{VRDU_REV}?recursive=1", headers=UA)
    with urllib.request.urlopen(req, timeout=120) as r:
        tree = json.load(r)["tree"]
    jobs = [(f"{VRDU}/{t['path']}", OUT / "vrdu" / PurePosixPath(t["path"]).name, t["size"]) for t in tree
            if t["type"] == "blob" and t["path"].startswith("ad-buy-form/main/")]
    jobs += [(f"{HIER}/gt/validation.jsonl.gz", OUT / "hiertext/validation.jsonl.gz", None),
             (f"{HIER}/LICENSE", OUT / "hiertext/LICENSE", None),
             ("https://open-images-dataset.s3.amazonaws.com/ocr/validation.tgz", OUT / "hiertext/validation.tgz",
              577088394)]
    with ThreadPoolExecutor(6) as ex:
        done = list(ex.map(lambda j: save(*j), jobs))
    (OUT / "acquisition_receipt.json").write_text(json.dumps(sorted(done, key=lambda r: r["path"]), indent=0))
    print(len(done), "files", sum(r["bytes"] for r in done), "bytes")


if __name__ == "__main__":
    sys.exit(main())
