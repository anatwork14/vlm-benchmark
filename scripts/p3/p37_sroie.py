"""P3.7: SROIE box files, parsed without losing text.

Release format, one box per line: x1,y1,x2,y2,x3,y3,x4,y4,transcript. Only the first eight commas are separators.
The HF mirror jsdnrs/ICDAR2019-SROIE (to_jsonl.py, load_task1_2) used line.strip().split(",") and kept tokens[8],
so every transcript was cut at its first comma. The mirror's columns cannot be repaired; original files are needed.
"""
from __future__ import annotations


def parse_box_line(line: str) -> tuple[list[int], str]:
    parts = line.rstrip("\r\n").split(",", 8)
    if len(parts) != 9:
        raise ValueError(f"expected 8 coordinates and a transcript, got {len(parts)} fields")
    return [int(x) for x in parts[:8]], parts[8]


def parse_box_file(text: str) -> list[tuple[list[int], str]]:
    return [parse_box_line(x) for x in text.lstrip("\ufeff").split("\n") if x.strip()]
