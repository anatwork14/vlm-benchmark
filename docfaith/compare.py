from collections import Counter, defaultdict

import numpy as np

from .evaluate import require
from .metrics import summarize


def compare(a, b, group, metric, reps=10000, seed=42, k=1):
    require(
        a["manifest_sha256"] == b["manifest_sha256"]
        and a["images_sha256"] == b["images_sha256"]
        and a["version"] == b["version"]
        and a["samples"].keys() == b["samples"].keys(),
        "incompatible reports",
    )
    require(
        reps > 0 and k > 0 and reps * 0.025 / k >= 20,
        "increase resamples for adjusted tails",
    )
    pairs = defaultdict(lambda: [Counter(), Counter()])
    for key, x in a["samples"].items():
        if x["group"] != group:
            continue
        y = b["samples"][key]
        require(x["cluster"] == y["cluster"] and y["group"] == group, "sample mismatch")
        for c, row in zip(pairs[x["cluster"]], (x, y)):
            c.update(row["counts"])
    n = len(pairs)
    require(n >= 2, "need at least two independent clusters in selected group")
    task = group.split("/")[1]
    sign = (
        -1
        if metric
        in {
            "cer",
            "bcer",
            "wer",
            "ffhr",
            "collision_rate",
            "collision_share",
            "invalid_json_rate",
            "missing_field_rate",
        }
        or metric.startswith("der_")
        else 1
    )

    def delta(pair):
        x, y = [summarize(task, c)[metric] for c in pair]
        require(
            x is not None and y is not None, "undefined metric in sample or resample"
        )
        return sign * (x - y)

    rng = np.random.default_rng(seed)
    items = [pairs[i] for i in sorted(pairs)]

    def sample(weights):
        result = [Counter(), Counter()]
        for w, pair in zip(weights, items):
            if w:
                for c, r in zip(result, pair):
                    c.update({m: int(w) * v for m, v in r.items()})
        return delta(result)

    values = [sample(rng.multinomial(n, [1 / n] * n)) for _ in range(reps)]
    return {
        "a": a["model"],
        "b": b["model"],
        "group": group,
        "metric": metric,
        "clusters": n,
        "delta_favoring_a": sample([1] * n),
        "ci": np.quantile(values, [0.025 / k, 1 - 0.025 / k]).tolist(),
        "family_size": k,
        "seed": seed,
        "reps": reps,
    }
