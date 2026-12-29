# Research Handoff — STARLIGHT-TEMPO (Adaptive Visual-Token Selection)

- **Evidence strength:** Strong causal motivation (`~4.8%` of tokens drive `81.92%` held-out recovery; non-target `~95.2%` drive `2.40%`), **zero** compute-reduction speedup demonstrated yet.
- **Supported assumption:** Causal task dependence is highly sparse in the post-merger visual-token grid.
- **Unsupported assumption:** Selective activation replacement is **not** equivalent to token removal/pruning and does **not** prove wall-clock latency savings.
- **Missing evidence:** Actual sequence-length reduction experiments measuring prefill latency, VRAM, and accuracy-vs-budget curves on non-ceiling tasks.
- **Recommended next experiment:** Oracle vs learned sparse visual-token retention on dense OCR/KIE and multi-item VQA with synchronized GPU timing.
- **Falsification criterion:** If actual token removal loses accuracy or fails to reduce end-to-end latency on realistic document sizes.
