"""Command line entry point."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from mp2.schemas import Agreement, TermsSheet


def _cmd_schemas(args: argparse.Namespace) -> int:
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for name, model in (("terms_sheet", TermsSheet), ("agreement", Agreement)):
        path = out / f"{name}.schema.json"
        path.write_text(json.dumps(model.model_json_schema(), indent=2), encoding="utf-8")
        print(path)
    return 0


def _cmd_generate(args: argparse.Namespace) -> int:
    from mp2.config import load_config
    from mp2.generate import generate

    config = load_config(Path(args.config))
    if args.agreement_prompt:
        config.run.agreement_prompt = Path(args.agreement_prompt)
    per_sheet = tuple(args.per_sheet) if args.per_sheet else None
    run_dir = generate(config, args.run_id, sheets=args.sheets, per_sheet=per_sheet)
    print(run_dir)
    return 0


def _cmd_validate(args: argparse.Namespace) -> int:
    from mp2.validate_stage import validate_run

    report = validate_run(Path(args.runs_dir) / args.run_id)
    print(json.dumps({k: report["by_kind"][k]["validation_rate"] for k in report["by_kind"]}))
    print(json.dumps(report["overall"]["errors_by_category"]))
    return 0


def _cmd_label(args: argparse.Namespace) -> int:
    from mp2.label_stage import label_run

    report = label_run(Path(args.runs_dir) / args.run_id, Path(args.thresholds))
    print(json.dumps({"pairs": report["pairs"], "skipped": report["skipped_invalid_pairs"]}))
    print(json.dumps(report.get("rates_overall", {})))
    print(json.dumps(report.get("mean_overlap_by_fit", {})))
    return 0


def _cmd_charts(args: argparse.Namespace) -> int:
    from mp2.charts import make_charts
    from mp2.label_stage import flags_frame, latest
    from mp2.labels import load_thresholds
    from mp2.runs import read_json, read_jsonl

    run_dir = Path(args.runs_dir) / args.run_id
    df = flags_frame(read_jsonl(latest(run_dir, "failure_labels")))
    schema = read_json(latest(run_dir, "schema_failure_modes"))
    # annotate with the thresholds the labels were made with
    thresholds = load_thresholds(Path(read_json(latest(run_dir, "failure_stats"))["thresholds"]))
    for path in make_charts(df, schema, run_dir / "visualizations", thresholds):
        print(path)
    return 0


def _cmd_correct(args: argparse.Namespace) -> int:
    from mp2.config import load_config
    from mp2.correct import correct_run
    from mp2.generate import make_caller

    config = load_config(Path(args.config))
    if config.corrector is None:
        raise SystemExit("config has no [corrector] section")
    stats = correct_run(Path(config.run.runs_dir) / args.run_id, make_caller(config.corrector),
                        Path(args.prompt))
    print(json.dumps({k: stats[k] for k in ("invalid_records", "corrected",
                                            "correction_rate", "mean_attempts_per_success")}))
    return 0


def _cmd_review(args: argparse.Namespace) -> int:
    from mp2.review import run_review

    print(run_review(Path(args.runs_dir) / args.run_id, round_no=args.round))
    return 0


def _cmd_review_summary(args: argparse.Namespace) -> int:
    from mp2.review import summarise

    print(json.dumps(summarise(Path(args.runs_dir) / args.run_id, round_no=args.round), indent=2))
    return 0


def _cmd_summary(args: argparse.Namespace) -> int:
    from mp2.summary import pipeline_summary

    print(json.dumps(pipeline_summary(Path(args.runs_dir) / args.run_id), indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="mp2")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("schemas", help="write the JSON schemas")
    p.add_argument("--out", default="docs/schemas")
    p.set_defaults(func=_cmd_schemas)

    p = sub.add_parser("generate", help="stage 1: generate terms sheets, agreements, pairs")
    p.add_argument("run_id")
    p.add_argument("--config", default="config.toml")
    p.add_argument("--sheets", type=int, help="override run.terms_sheets (pilot runs)")
    p.add_argument("--per-sheet", type=int, nargs=2, metavar=("MIN", "MAX"))
    p.add_argument("--agreement-prompt", help="override run.agreement_prompt")
    p.set_defaults(func=_cmd_generate)

    p = sub.add_parser("validate", help="stage 2: validate and categorize failures")
    p.add_argument("run_id")
    p.add_argument("--runs-dir", default="runs")
    p.set_defaults(func=_cmd_validate)

    p = sub.add_parser("label", help="stage 3: six failure labels per valid pair")
    p.add_argument("run_id")
    p.add_argument("--runs-dir", default="runs")
    p.add_argument("--thresholds", default="config/labels_v3.toml")
    p.set_defaults(func=_cmd_label)

    p = sub.add_parser("charts", help="stage 4: the six charts as PNG")
    p.add_argument("run_id")
    p.add_argument("--runs-dir", default="runs")
    p.set_defaults(func=_cmd_charts)

    p = sub.add_parser("correct", help="stage 5: correction loop on the invalid records")
    p.add_argument("run_id")
    p.add_argument("--config", default="config.toml")
    p.add_argument("--prompt", default="prompts/corrector_v1.md")
    p.set_defaults(func=_cmd_correct)

    p = sub.add_parser("review", help="step 3: the human spot check of 10 labeled pairs")
    p.add_argument("run_id")
    p.add_argument("--runs-dir", default="runs")
    p.add_argument("--round", type=int, default=1,
                   help="spot-check round; round 2+ draws a fresh sample excluding earlier ones")
    p.set_defaults(func=_cmd_review)

    p = sub.add_parser("review-summary", help="agreement between the reviewer and the labels")
    p.add_argument("run_id")
    p.add_argument("--runs-dir", default="runs")
    p.add_argument("--round", type=int, default=1)
    p.set_defaults(func=_cmd_review_summary)

    p = sub.add_parser("summary", help="write pipeline_summary_{stamp}.json for a run")
    p.add_argument("run_id")
    p.add_argument("--runs-dir", default="runs")
    p.set_defaults(func=_cmd_summary)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
