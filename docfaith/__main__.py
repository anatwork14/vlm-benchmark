import argparse
import json
from importlib import import_module
from pathlib import Path

from .compare import compare
from .demo import generate
from .evaluate import evaluate, validate
from .inference import preflight, run


def main():
    p = argparse.ArgumentParser(prog="docfaith")
    subs = p.add_subparsers(dest="cmd", required=True)
    demo = subs.add_parser("demo")
    demo.add_argument("folder")
    demo.add_argument("--config", default="configs/demo.json")
    demo.add_argument("--font", default="DejaVuSans.ttf")
    subs.add_parser("validate").add_argument("manifest")
    infer = subs.add_parser("infer")
    infer.add_argument("requests")
    infer.add_argument("output")
    infer.add_argument("--adapter", required=True, help="Trusted local module:function")
    score = subs.add_parser("score")
    for name in ("manifest", "predictions", "output"):
        score.add_argument(name)
    score.add_argument("--model", required=True)
    comp = subs.add_parser("compare")
    for name in ("a", "b", "group", "metric"):
        comp.add_argument(name)
    for name, default in [("seed", 42), ("reps", 10000), ("k", 1)]:
        comp.add_argument("--" + name, type=int, default=default)
    a = p.parse_args()
    if a.cmd == "demo":
        generate(a.folder, a.config, a.font)
    elif a.cmd == "validate":
        print(len(validate(a.manifest)), "records")
    elif a.cmd == "infer":
        preflight(a.requests)
        module, fn = a.adapter.split(":", 1)
        run(a.requests, a.output, getattr(import_module(module), fn))
    elif a.cmd == "score":
        result = evaluate(a.manifest, a.predictions, a.model)
        with open(a.output, "x", encoding="utf8") as f:
            json.dump(result, f, indent=2, allow_nan=False)
        print(json.dumps(result["quads"], indent=2))
    else:
        print(
            json.dumps(
                compare(
                    *[
                        json.loads(Path(f).read_text(encoding="utf8"))
                        for f in (a.a, a.b)
                    ],
                    a.group,
                    a.metric,
                    a.reps,
                    a.seed,
                    a.k,
                ),
                indent=2,
            )
        )


if __name__ == "__main__":
    main()
