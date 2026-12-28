# Dataset card · demo-1

| Property | Value |
|---|---|
| Languages | Vietnamese and English |
| Source | Original synthetic price lists generated offline by [demo.py](../docfaith/demo.py) |
| Unit | One shared template family, two language versions, four renders per language |
| Tasks | One page transcription, one structured extraction and one grounded question per render |
| Split | smoke only, 8 files and 24 records, one independent cluster |
| Labels | Produced from the same strings used for rendering, with the target text box from Pillow |
| Intended use | Pipeline checks, metrics development and adapter debugging |
| Limitations | Single layout, short numbers, no handwriting, noise or real-world sampling |

O and S are separate deterministic renders and may be pixel-identical. This tests the scorer contract only. Use a controlled redraw and independent human QC for a real editing experiment. The filenames reveal the variant. Adapters should receive only decoded pixels and prompt text. Never train or rank models on the smoke split. For reproducible renders record the font file hash, Pillow version and image digest.

## Source intake

[sources.csv](sources.csv) is a discovery register. Its 53 links include mirrors, papers and project pages. Labels may group several related sources. They are unverified leads, not 53 approved datasets. No source images are bundled. The [preparation script](../docs/prepare.md) fetches three selected subsets on explicit invocation.

Before accepting a source, record canonical owner, release, URL, split, checksums, language per example, annotation provenance, available ground truth, licensing for code/images/labels separately, permission for derivatives, redistribution and external API use. Check near duplicates and templates across splits. Record unknown training contamination explicitly. Use independent review and adjudication for new labels. Keep related edits, translations and pages in a common cluster. A public split can still contain personal data.

Keep raw documents, mappings, outputs and logs out of Git. Review text, image regions, EXIF, filenames and model outputs. Only verified redacted or PII-free examples may enter the evaluator. These metadata flags are assertions supplied by the curator. The validator cannot establish consent or detect PII. Local processing is the default. Share only cleared aggregate results. Remove any question whose evidence was redacted.
