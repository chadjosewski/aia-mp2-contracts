"""Command line entry point. Pipeline stages are added as they are built."""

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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="mp2")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("schemas", help="write the JSON schemas the generator prompts use")
    p.add_argument("--out", default="docs/schemas")
    p.set_defaults(func=_cmd_schemas)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
