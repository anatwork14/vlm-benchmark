"""Rule-based QA category tagging (transparent, deterministic, never a label of truth).

Categories are *descriptive tags* applied to source-native or newly-authored
questions. They never verify the answer and never create QA pairs.
Every tag records its basis so coverage can be audited.
"""
from __future__ import annotations

import re

from .common import nfc

CMP = re.compile(r"\b(higher|lower|greater|larger|smaller|more than|less than|bigger|compare|"
                 r"highest|lowest|largest|smallest|maximum|minimum|which is (?:more|less)|"
                 r"cao h[ơo]n|th[ấa]p h[ơo]n|l[ớo]n h[ơo]n|nh[ỏo] h[ơo]n|so s[áa]nh|cao nh[ấa]t|th[ấa]p nh[ấa]t)\b", re.I)
ARITH = re.compile(r"\b(sum|total of|difference|average|mean|ratio|percent(?:age)?|how many|"
                   r"increase|decrease|change|growth|t[ổo]ng|trung b[ìi]nh|ch[êe]nh l[ệe]ch|"
                   r"t[ăa]ng|gi[ảa]m|bao nhi[êe]u)\b", re.I)
SPATIAL = re.compile(r"\b(left|right|above|below|top|bottom|next to|beside|under|over|"
                     r"tr[áa]i|ph[ảa]i|b[êe]n tr[êe]n|b[êe]n d[ưu][ớo]i|ph[íi]a tr[êe]n|ph[íi]a d[ưu][ớo]i)\b", re.I)
RC = re.compile(r"\b(row|column|cell|header|c[ộo]t|h[àa]ng|d[òo]ng|[ôo])\b", re.I)
READ = re.compile(r"\b(what (?:is|does) (?:the )?(?:text|word|title|heading|caption|label)|read|written|"
                  r"says?|v[ăa]n b[ảa]n|ghi g[ìi]|vi[ếe]t g[ìi])\b", re.I)
ENTITY = re.compile(r"\b(company|name|address|date|total|invoice (?:no|number)|merchant|"
                    r"t[êe]n|[đd][ịi]a ch[ỉi]|ng[àa]y|t[ổo]ng|s[ốo] h[óo]a [đd][ơo]n)\b", re.I)


def classify_question(q: str, *, domain: str, answerability: str, n_evidence: int | None,
                      doc_text: str | None = None, answers: list[str] | None = None) -> dict:
    q = nfc(q)
    tags, basis = [], []
    if answerability == "unanswerable":
        return {"category": "unanswerable", "secondary": [], "basis": "answerability_flag"}
    cmp_, ari, spa = bool(CMP.search(q)), bool(ARITH.search(q)), bool(SPATIAL.search(q))
    repeated = False
    if doc_text and answers:
        a = answers[0].strip()
        if len(a) >= 2 and doc_text.count(a) >= 2:
            repeated = True
    if repeated:
        tags.append("repeated_value_disambiguation"); basis.append("answer_occurs_multiple_times_in_ocr")
    if cmp_ and ari:
        tags.append("multi_step_reasoning"); basis.append("compare+arith_cues")
    elif ari:
        tags.append("arithmetic_reasoning"); basis.append("arith_cue")
    elif cmp_:
        tags.append("numerical_comparison"); basis.append("compare_cue")
    if spa:
        tags.append("spatial_reasoning"); basis.append("spatial_cue")
    if domain == "tables" and RC.search(q):
        tags.append("row_column_association"); basis.append("table_row_col_cue")
    if n_evidence is not None and n_evidence >= 2:
        tags.append("cross_region_evidence_retrieval" if (cmp_ or ari) else "multi_region_retrieval")
        basis.append("evidence_regions>=2")
    if READ.search(q):
        tags.append("direct_text_recognition"); basis.append("read_cue")
    if ENTITY.search(q) and domain in ("receipts_invoices", "forms_structured", "financial_documents"):
        tags.append("entity_extraction" if not RC.search(q) else "key_value_association")
        basis.append("entity_cue")
    if not tags:
        if n_evidence == 1:
            tags.append("single_region_lookup"); basis.append("single_evidence_region")
        else:
            tags.append("unclassified"); basis.append("no_rule_matched")
    return {"category": tags[0], "secondary": tags[1:], "basis": ";".join(basis)}


def answer_type(answers: list[str]) -> str:
    if not answers:
        return "none"
    a = answers[0].strip()
    if re.fullmatch(r"[\(\-+]?\$?\s*\d[\d.,\s]*%?\)?", a):
        return "number"
    if re.fullmatch(r"\d{1,4}[/\-.]\d{1,2}[/\-.]\d{1,4}", a):
        return "date"
    if a.lower() in ("yes", "no", "true", "false", "có", "không"):
        return "boolean"
    if len(answers) > 1:
        return "list"
    return "extractive_text" if len(a.split()) <= 12 else "free_text"
