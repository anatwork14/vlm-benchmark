# Research Handoff — ORBIT (Selective Latent Recurrence)

- **Evidence strength:** Indirect / prerequisite only (oracle post-merger patching verified; **no** autonomous recurrence tested).
- **Supported assumption:** Visual evidence driving answer preference is tightly localized at the post-merger interface (`~4.8%` tokens recover `81.92%` held-out margin, `302/304` sign switches).
- **Unsupported assumption:** Oracle donor-activation restoration does **not** prove that a failing model can recover the answer autonomously via latent recurrence.
- **Missing evidence:** Genuine natural-failure cohort where target information is present in hidden states despite wrong greedy output; decoder layer-wise causal localization.
- **Recommended next experiment:** Teacher-forced layer-wise readout + non-oracle recurrence test on natural OCR/KIE reading-order failures (e.g., `4B` EN table reads).
- **Falsification criterion:** If failing natural-cohort hidden states lack target information or fixed/selective recurrence fails to beat matched single-pass controls.
