# Human-verifiable annotation protocol (P3)

Needed because native QA covers only part of the target (see the final report). Machine candidates may exist but never count as verified.

1. `annotate.make_tasks` lists qualifying pages (not quarantined, licence not blocked). Modes: `author` (write up to 5 questions per page) and `review_candidate` (judge an existing machine-generated QA).
2. Two different people annotate independently. Each author task needs a question, the exact printed answer, an answerability flag and an evidence box in pixels. Review tasks need `accept`, `correct` (with the corrected answer) or `reject`.
3. `annotate.merge` accepts a row only if both agree (normalized NFC casefold answer and question; evidence box IoU >= 0.5; or two accepts/two matching corrections). Everything else goes to an adjudication queue resolved by a third person.
4. Output provenance is `newly_authored_human` or `machine_candidate_human_verified`. Both are counted separately from `source_native`.
5. Annotators must be human (`annotator_kind: human`), may not be the evaluated models, and A and B must differ. No external AI API is used on private pages.
6. Categories follow `QA_CATEGORIES` in `schema.py`; the rule-based tagger (`qa.py`) only pre-fills tags for review.
7. Agreement statistics (answer exact match, box IoU, kappa on categories) must be reported with the released split. Annotation files stay in `private/p3/annotations/`.
