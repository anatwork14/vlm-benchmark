"""Resumable, version-pinned, checksum-verified acquisition.

* ``plan``  : build an immutable plan for a Hugging Face dataset revision from the
              tree API (sizes + LFS sha256 oids / git blob sha1 as upstream checksums).
* ``fetch`` : download plan entries into ``private/p3/raw/<source>/<revision>/``.
              Skips files whose verified size+hash already match, resumes ``.part``
              files with HTTP Range, verifies the upstream checksum, then records our
              own SHA-256. Never bypasses a checksum failure. Never uses credentials.
* Gated / 401 / 403 / 404 responses are recorded as BLOCKED_ACCESS; other entries continue.
Exit code is 0 only if every requested entry is verified.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from .common import (git_blob_sha1, read_json, sha256_file, sub, write_json)

UA = "vlm-benchmark-p3-acquire/1 (research dataset intake)"
HF = "https://huggingface.co"


def _get(url: str, headers: dict | None = None, timeout: int = 60):
    req = urllib.request.Request(url, headers={"User-Agent": UA, **(headers or {})})
    return urllib.request.urlopen(req, timeout=timeout)


def hf_json(path: str):
    with _get(f"{HF}{path}") as r:
        return json.loads(r.read())


def build_hf_plan(repo: str, revision: str | None = None, *, include: tuple[str, ...] = (),
                  exclude: tuple[str, ...] = (), include_re: str | None = None) -> dict:
    """Pin ``revision`` to a commit sha and list files with upstream checksums."""
    info = hf_json(f"/api/datasets/{repo}" + (f"/revision/{revision}" if revision else ""))
    sha = info["sha"]
    files, cursor = [], None
    url = f"/api/datasets/{repo}/tree/{sha}?recursive=true&expand=false&limit=1000"
    while url:
        with _get(HF + url) as r:
            batch = json.loads(r.read())
            link = r.headers.get("Link", "")
        files += [e for e in batch if e["type"] == "file"]
        url = None
        for part in link.split(","):
            if 'rel="next"' in part:
                url = part.split(";")[0].strip().strip("<>").replace(HF, "")
    entries = []
    for e in sorted(files, key=lambda x: x["path"]):
        p = e["path"]
        if include and not any(p.startswith(i) or p.endswith(i) for i in include):
            continue
        if any(p.startswith(x) or p.endswith(x) for x in exclude):
            continue
        if include_re and not re.search(include_re, p):
            continue
        lfs = e.get("lfs")
        entries.append({
            "path": p, "size": (lfs or e)["size"],
            "checksum": ({"algo": "sha256", "value": lfs["oid"], "origin": "upstream_lfs_oid"} if lfs else
                         {"algo": "git_blob_sha1", "value": e["oid"], "origin": "upstream_git_oid"}),
            "url": f"{HF}/datasets/{repo}/resolve/{sha}/{urllib.parse.quote(p)}",
        })
    return {"schema": "p3-acq-plan-1", "source": repo, "kind": "huggingface_dataset",
            "revision": sha, "card_license": (info.get("cardData") or {}).get("license", "UNKNOWN"),
            "gated": info.get("gated", False), "total_bytes": sum(x["size"] for x in entries),
            "files": entries}


def verify(path: Path, entry: dict) -> bool:
    if not path.is_file() or path.stat().st_size != entry["size"]:
        return False
    c = entry["checksum"]
    got = sha256_file(path) if c["algo"] == "sha256" else git_blob_sha1(path)
    return got == c["value"]


def fetch_one(entry: dict, dest: Path, *, retries: int = 6) -> dict:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if verify(dest, entry):
        return {"path": entry["path"], "state": "SKIPPED_VERIFIED"}
    part = dest.with_name(dest.name + ".part")
    last = None
    for attempt in range(retries):
        have = part.stat().st_size if part.exists() else 0
        if have > entry["size"]:
            part.unlink()
            have = 0
        try:
            if have < entry["size"]:
                hdr = {"Range": f"bytes={have}-"} if have else {}
                with _get(entry["url"], hdr, timeout=120) as r:
                    code = r.status
                    if have and code != 206:  # server ignored Range -> restart
                        have = 0
                    with part.open("ab" if have else "wb") as f:
                        shutil.copyfileobj(r, f, 1 << 20)
            if not verify(part, entry):
                sz = part.stat().st_size
                part.unlink(missing_ok=True)
                return {"path": entry["path"], "state": "CHECKSUM_FAILED", "got_size": sz}
            part.replace(dest)
            return {"path": entry["path"], "state": "DOWNLOADED"}
        except urllib.error.HTTPError as e:
            if e.code in (401, 403, 404):
                return {"path": entry["path"], "state": "BLOCKED_ACCESS", "http": e.code}
            last = f"http {e.code}"
            if e.code == 429:  # rate limited: honour Retry-After, back off generously
                time.sleep(min(120, float(e.headers.get("Retry-After") or 10 * (attempt + 1))))
                continue
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            last = repr(e)
        time.sleep(2 ** attempt)
    return {"path": entry["path"], "state": "ERROR", "error": last}


def storage_check(plan: dict, root: Path, factor: float = 0.5) -> dict:
    free = shutil.disk_usage(root).free
    need = plan["total_bytes"]
    return {"need_bytes": need, "free_bytes": free, "ok": need < free * factor}


def run_fetch(plan_path: Path, *, allow_large: bool = False, only: list[str] | None = None, workers: int = 8) -> int:
    plan = read_json(plan_path)
    raw = sub("raw") / plan["source"].replace("/", "__") / plan["revision"]
    entries = [e for e in plan["files"] if not only or any(e["path"].startswith(o) for o in only)]
    sc = storage_check({"total_bytes": sum(e["size"] for e in entries)}, sub("raw"))
    print(json.dumps({"source": plan["source"], "revision": plan["revision"], "files": len(entries), **sc}))
    if not sc["ok"] and not allow_large:
        print("STORAGE_ESTIMATE_EXCEEDS_BUDGET; rerun with --allow-large", file=sys.stderr)
        return 3
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=workers) as ex:  # results keep plan order
        results = list(ex.map(lambda e: fetch_one(e, raw / e["path"]), entries))
    states = {}
    for r in results:
        states[r["state"]] = states.get(r["state"], 0) + 1
    ok = all(r["state"] in ("SKIPPED_VERIFIED", "DOWNLOADED") for r in results)
    rec = {"source": plan["source"], "revision": plan["revision"], "states": states,
           "ok": ok, "failures": [r for r in results if r["state"] not in ("SKIPPED_VERIFIED", "DOWNLOADED")]}
    if ok:
        rec["own_sha256"] = {e["path"]: sha256_file(raw / e["path"]) for e in entries}
    write_json(sub("manifests") / f"acquired_{plan['source'].replace('/', '__')}_{plan['revision'][:12]}.json", rec)
    print(json.dumps({k: rec[k] for k in ("states", "ok")}))
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("plan")
    p.add_argument("repo")
    p.add_argument("--revision")
    p.add_argument("--include", nargs="*", default=[])
    p.add_argument("--exclude", nargs="*", default=[])
    p.add_argument("--include-re")
    p.add_argument("--out", type=Path)
    f = sp.add_parser("fetch")
    f.add_argument("plan", type=Path)
    f.add_argument("--allow-large", action="store_true")
    f.add_argument("--only", nargs="*")
    f.add_argument("--workers", type=int, default=8)
    a = ap.parse_args(argv)
    if a.cmd == "plan":
        plan = build_hf_plan(a.repo, a.revision, include=tuple(a.include), exclude=tuple(a.exclude),
                             include_re=a.include_re)
        out = a.out or sub("manifests") / f"plan_{a.repo.replace('/', '__')}_{plan['revision'][:12]}.json"
        if out.exists():
            raise SystemExit(f"plan exists (immutable): {out}")
        write_json(out, plan, exist_ok=False)
        print(out, plan["total_bytes"], "bytes", len(plan["files"]), "files")
        return 0
    return run_fetch(a.plan, allow_large=a.allow_large, only=a.only, workers=a.workers)


if __name__ == "__main__":
    raise SystemExit(main())
