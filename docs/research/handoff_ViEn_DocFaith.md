# Research Handoff — ViEn-DocFaith (Benchmark Design)

- **Evidence strength:** Strongly supported by P2.5–P2.8 measurements.
- **Key benchmark requirements established:**
  1. **Always separate** strict output-contract metrics from deterministic adapter-recovered content metrics (Markdown fencing caused `100%` strict KIE parse failure; `\t`/newline formatting caused `99.0%` of `2B` VI OCR strict CER).
  2. **Always evaluate independently:** content recognition (OCR/KIE/VQA answer), explicit spatial grounding (`0–1000` normalized Qwen coords vs pixels + assisted row-ID), and counterfactual faithfulness (`O/T/R` + target masking).
  3. **Avoid ceiling tasks** for scaling comparisons (`answer_only_vqa` hit `0.990–1.000` even at `180` visual tokens).
- **Recommended next experiment:** Apply the corrected versioned evaluator profiles to non-synthetic documents once authorized (P3).
