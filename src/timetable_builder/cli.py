"""Command line interface."""
from __future__ import annotations

import argparse
import shutil
import sys
from importlib import resources
from pathlib import Path

from . import __version__
import json
import re
import webbrowser

from .config import Config, ConfigError, load_config
from .questionnaire import read_questionnaire, write_questionnaire
from .excel_export import export_excel
from .html_export import export_html, export_json
from .scheduler import schedule
from .validate import validate


def _build(cfg, args, stem: str, report: list[str] | None = None) -> int:
    result = schedule(cfg, seed=args.seed)
    errors = validate(result)

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    wanted = {f.strip() for f in args.formats.split(",")}
    written = []
    if "xlsx" in wanted:
        written.append(export_excel(result, str(out / f"{stem}.xlsx")))
    if "html" in wanted:
        written.append(export_html(result, str(out / f"{stem}.html")))
    if "json" in wanted:
        written.append(export_json(result, str(out / f"{stem}.json")))

    for path in written:
        print(f"wrote {path}")
    for line in report or []:
        print(f"  note: {line}")
    if result.warnings:
        print(f"{len(result.warnings)} scheduling note(s); first few:")
        for w in result.warnings[:5]:
            print(f"  - {w}")
    if errors:
        print(f"VALIDATION FAILED: {len(errors)} rule violation(s)", file=sys.stderr)
        for e in errors[:20]:
            print(f"  - {e}", file=sys.stderr)
        return 1
    print("validation passed: all hard rules satisfied")
    html = out / f"{stem}.html"
    if getattr(args, "open", False) and html.exists():
        webbrowser.open(html.resolve().as_uri())
    return 0


def _generate(args) -> int:
    try:
        cfg = load_config(args.config)
    except (ConfigError, OSError, ValueError) as exc:
        print(f"Config error: {exc}", file=sys.stderr)
        return 2
    return _build(cfg, args, args.name or Path(args.config).stem)


def _from_questionnaire(args) -> int:
    path = Path(args.input)
    if not path.exists():
        print(f"Can't find the questionnaire '{path}'. Save it next to this program as "
              f"Timetable_Questionnaire.xlsx, or pass its path.", file=sys.stderr)
        return 2
    try:
        raw, notes = read_questionnaire(path)
        cfg = Config(raw)
    except ConfigError as exc:
        print(f"Please fix the questionnaire: {exc}", file=sys.stderr)
        return 2
    except (OSError, ValueError, KeyError) as exc:
        print(f"Could not read '{path}': {exc}", file=sys.stderr)
        return 2
    stem = args.name or re.sub(r"_?-_?", "-", re.sub(r"[^A-Za-z0-9-]+", "_", cfg.name)).strip("_-") or "timetable"
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    cfg_path = out / f"{stem}.config.json"
    cfg_path.write_text(json.dumps(raw, indent=2), encoding="utf-8")
    print(f"read {path} -> {len(cfg.batches)} batches, {len(cfg.teachers)} teachers, "
          f"{len(cfg.rooms)} rooms, {len(cfg.days)} days")
    print(f"wrote {cfg_path}")
    return _build(cfg, args, stem, notes)


def _questionnaire(args) -> int:
    target = Path(args.out)
    if target.exists() and not args.force:
        print(f"{target} already exists (use --force to overwrite)", file=sys.stderr)
        return 1
    raw = None
    if args.from_config:
        try:
            raw = load_config(args.from_config).raw
        except (ConfigError, OSError, ValueError) as exc:
            print(f"Config error: {exc}", file=sys.stderr)
            return 2
    write_questionnaire(target, raw)
    print(f"wrote questionnaire to {target}")
    return 0


def _validate(args) -> int:
    try:
        cfg = load_config(args.config)
    except (ConfigError, OSError, ValueError) as exc:
        print(f"Config error: {exc}", file=sys.stderr)
        return 2
    print(f"config OK: {len(cfg.batches)} batches, {len(cfg.teachers)} teachers, "
          f"{len(cfg.days)} days, {len(cfg.periods)} periods")
    return 0


def _init(args) -> int:
    target = Path(args.out)
    if target.exists() and not args.force:
        print(f"{target} already exists (use --force to overwrite)", file=sys.stderr)
        return 1
    src = resources.files("timetable_builder").joinpath("templates/example_config.json")
    with resources.as_file(src) as p:
        shutil.copyfile(p, target)
    print(f"wrote starter config to {target}")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="timetable-builder",
        description="Generate rule-checked weekly timetables from a JSON config.")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)

    g = sub.add_parser("generate", help="build a timetable and export it")
    g.add_argument("--config", required=True, help="path to the JSON config")
    g.add_argument("--out", default="output", help="output folder (default: output)")
    g.add_argument("--formats", default="xlsx,html,json", help="comma list of xlsx,html,json")
    g.add_argument("--seed", type=int, default=None, help="override the config seed")
    g.add_argument("--name", default=None, help="output file name without extension")
    g.add_argument("--open", action="store_true", help="open the web page when done")
    g.set_defaults(func=_generate)

    q = sub.add_parser("from-questionnaire",
                       help="build a timetable straight from a filled questionnaire (.xlsx)")
    q.add_argument("--input", default="Timetable_Questionnaire.xlsx", help="filled questionnaire")
    q.add_argument("--out", default="output", help="output folder (default: output)")
    q.add_argument("--formats", default="xlsx,html,json", help="comma list of xlsx,html,json")
    q.add_argument("--seed", type=int, default=None, help="override the arrangement number")
    q.add_argument("--name", default=None, help="output file name without extension")
    q.add_argument("--open", action="store_true", help="open the web page when done")
    q.set_defaults(func=_from_questionnaire)

    w = sub.add_parser("questionnaire", help="write a blank (or pre-filled) questionnaire workbook")
    w.add_argument("--out", default="Timetable_Questionnaire.xlsx")
    w.add_argument("--from-config", default=None, help="pre-fill from an existing JSON config")
    w.add_argument("--force", action="store_true")
    w.set_defaults(func=_questionnaire)

    v = sub.add_parser("check-config", help="validate a config without scheduling")
    v.add_argument("--config", required=True)
    v.set_defaults(func=_validate)

    i = sub.add_parser("init", help="write a starter config you can edit")
    i.add_argument("--out", default="my_timetable.json")
    i.add_argument("--force", action="store_true")
    i.set_defaults(func=_init)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
