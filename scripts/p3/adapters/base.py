"""Adapter contract. An adapter reads PINNED RAW data (never P1 outputs) and yields
``Item`` dicts; it never decides eligibility, role, license status or lineage.

Item keys:
  doc: partial canonical record (source_dataset, source_revision, original_source_id,
       upstream_source_id, original_split, domain, language, language_verification,
       document_family_id, page_label, diversity_key, license_status_hint)
  image_bytes, image_ext
  ocr: None | {"regions": [...], "raw": <untouched source annotation>}
  kie: None | {"source_native_schema": str, "fields": [...], "raw": ...}
  qa:  list of question dicts (see schema.validate_qa) ; each has provenance source_native
"""
from __future__ import annotations

import re
from hashlib import sha256
from typing import Iterator

from ..common import nfc

VI_CHARS = re.compile(r"[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ]", re.I)


def stable_id(prefix: str, *parts: str, n: int = 16) -> str:
    return f"{prefix}-{sha256('|'.join(parts).encode()).hexdigest()[:n]}"


def ocr_region(text: str, bbox=None, polygon=None, lang=None, rtype="text") -> dict:
    t = nfc(text) if False else text
    r = {"text_original": t, "text_nfc": nfc(t), "region_type": rtype, "language": lang or "unknown",
         "numeric_spans": [m.span() for m in re.finditer(r"\d[\d.,]*", t)],
         "vi_diacritic_count": len(VI_CHARS.findall(nfc(t)))}
    if bbox is not None:
        r["bbox"] = [int(x) if float(x).is_integer() else float(x) for x in bbox]
    if polygon is not None:
        r["polygon"] = polygon
    return r


def script_language(texts: list[str]) -> str:
    """Heuristic script check used only to FLAG mismatches with the source-stated language."""
    s = " ".join(texts)
    return "vi" if len(VI_CHARS.findall(nfc(s))) >= 3 else "en_or_other"


class Adapter:
    name = "base"

    def __init__(self, raw_root, limit=None):
        self.raw_root = raw_root
        self.limit = limit

    def items(self) -> Iterator[dict]:  # pragma: no cover
        raise NotImplementedError
