"""P2.3 standardized experiment artifact writer (11 required files)."""

from __future__ import annotations

import csv
import json
import platform
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from .diagnostics import decompose_kie, decompose_ocr, decompose_vqa
from .evaluate import evaluate, load


def write_experiment_artifacts(
    out_dir: Path,
    manifest_path: Path,
    predictions_path: Path,
    *,
    model_name: str,
    experiment_manifest: dict[str, Any],
    environment: dict[str, Any] | None = None,
) -> list[str]:
    """Generate all 11 standardized P2.3 output artifacts in out_dir."""
    out_dir.mkdir(parents=True, exist_ok=True)
    m_rows = load(manifest_path)
    p_rows = load(predictions_path)

    # 1. experiment_manifest.json
    (out_dir / "experiment_manifest.json").write_text(
        json.dumps(experiment_manifest, indent=2, sort_keys=True) + "\n", encoding="utf8"
    )
    # 2. environment.json
    env = environment or {"python": platform.python_version(), "platform": platform.platform()}
    (out_dir / "environment.json").write_text(
        json.dumps(env, indent=2, sort_keys=True) + "\n", encoding="utf8"
    )
    # 3. predictions.jsonl (copy if different path)
    dst_preds = out_dir / "predictions.jsonl"
    if predictions_path.resolve() != dst_preds.resolve():
        dst_preds.write_text(predictions_path.read_text(encoding="utf8"), encoding="utf8")
    # 4. instrumentation.jsonl
    with (out_dir / "instrumentation.jsonl").open("w", encoding="utf8") as fi:
        for key in sorted(p_rows):
            pr = p_rows[key]
            fi.write(
                json.dumps(
                    {"id": key, "instrumentation": pr.get("instrumentation"), "timing": pr.get("timing")},
                    ensure_ascii=False,
                )
                + "\n"
            )
    # 5. failure_analysis.jsonl
    failures = []
    with (out_dir / "failure_analysis.jsonl").open("w", encoding="utf8") as ff:
        for key in sorted(m_rows):
            mr = m_rows[key]
            pr = p_rows.get(key, {"text": "", "status": "missing"})
            raw = pr.get("text", "")
            if mr["task"] == "ocr":
                diag = decompose_ocr(mr["gt"], raw)
            elif mr["task"] == "kie":
                diag = decompose_kie(mr["gt"], raw, finish_reason=pr.get("finish_reason"))
            else:
                diag = decompose_vqa(mr["gt"], raw)
            row = {
                "id": key,
                "task": mr["task"],
                "task_profile": mr.get("task_profile"),
                "language": mr["language"],
                "variant": mr["variant"],
                "template_id": mr["template_id"],
                **diag,
            }
            failures.append(row)
            ff.write(json.dumps(row, ensure_ascii=False) + "\n")

    # 6. aggregate_metrics.json (official offline evaluator)
    rep = evaluate(manifest_path, dst_preds, model_name)
    (out_dir / "aggregate_metrics.json").write_text(
        json.dumps(rep, indent=2, sort_keys=True) + "\n", encoding="utf8"
    )

    # 7. per_task_metrics.csv
    with (out_dir / "per_task_metrics.csv").open("w", newline="", encoding="utf8") as f:
        w = csv.writer(f)
        w.writerow(["group", "n", "completion", "scores_json"])
        for g in sorted(rep["groups"]):
            info = rep["groups"][g]
            w.writerow([g, info["counts"]["n"], info["completion"], json.dumps(info["scores"], sort_keys=True)])

    # 8. per_template_metrics.csv
    by_tmpl: dict[tuple[str, str], Counter] = defaultdict(Counter)
    for fr in failures:
        ok = fr.get("strict_em") or fr.get("strict_match") or fr.get("category") == "exact_match"
        by_tmpl[(fr["template_id"], fr["task_profile"] or fr["task"])].update(n=1, ok=int(bool(ok)))
    with (out_dir / "per_template_metrics.csv").open("w", newline="", encoding="utf8") as f:
        w = csv.writer(f)
        w.writerow(["template_id", "task_profile", "n", "exact_ok", "exact_rate"])
        for (tid, tp), c in sorted(by_tmpl.items()):
            w.writerow([tid, tp, c["n"], c["ok"], round(c["ok"] / c["n"], 6)])

    # 9. counterfactual_metrics.csv
    with (out_dir / "counterfactual_metrics.csv").open("w", newline="", encoding="utf8") as f:
        w = csv.writer(f)
        w.writerow(["language", "n_quads", "selective_acc", "stable", "target", "rival"])
        for lang, q in sorted(rep["quads"].items()):
            w.writerow([lang, q["counts"]["n"], q["selective_acc"], q["stable"], q["target"], q["rival"]])

    # 10. runtime_summary.csv
    with (out_dir / "runtime_summary.csv").open("w", newline="", encoding="utf8") as f:
        w = csv.writer(f)
        w.writerow(["group", "metric", "n", "p50", "p95"])
        for g in sorted(rep["groups"]):
            for mk, mv in sorted(rep["groups"][g]["timing"].items()):
                w.writerow([g, mk, mv["n"], mv["p50"], mv["p95"]])

    # 11. execution_receipt.json
    artifact_names = [
        "experiment_manifest.json",
        "environment.json",
        "predictions.jsonl",
        "instrumentation.jsonl",
        "failure_analysis.jsonl",
        "aggregate_metrics.json",
        "per_task_metrics.csv",
        "per_template_metrics.csv",
        "counterfactual_metrics.csv",
        "runtime_summary.csv",
        "execution_receipt.json",
    ]
    receipt = {
        "model_name": model_name,
        "status": "COMPLETE",
        "samples": len(m_rows),
        "artifacts": artifact_names,
    }
    (out_dir / "execution_receipt.json").write_text(
        json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf8"
    )
    return artifact_names
