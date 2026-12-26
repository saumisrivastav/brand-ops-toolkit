"""Brand tools.

  python3 -m brandops check  content/*.md --brand examples/brand.yml
  python3 -m brandops brief  examples/brief.yml --brand examples/brand.yml -o brief.md
  python3 -m brandops report ads.csv --previous last-week.csv --orders orders.csv --rules examples/report.yml -o report.md

`check` and `report` need no key. `brief --outline` does not either.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml

from . import brief, report, voice
from .providers import ProviderError


def read(path):
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise ValueError(f"{path} should be a list of `key: value` settings")
    return data


def save(text, out):
    if out:
        Path(out).write_text(text, encoding="utf-8")
        print(out)
    else:
        print(text)


def _escape(s):
    return s.replace("%", "%25").replace("\r", "").replace("\n", "%0A")


def cmd_check(a):
    brand = read(a.brand)
    errors = warnings = 0
    for name in a.files:
        text = sys.stdin.read() if name == "-" else Path(name).read_text(encoding="utf-8")
        found = voice.check(text, brand)
        if a.deep:
            found = sorted(found + voice.deep(text, brand), key=lambda f: (f.line, f.col))
        for f in found:
            errors += f.level == "error"
            warnings += f.level == "warning"
            if a.format == "github":
                print(f"::{f.level} file={name},line={f.line},col={f.col}::{_escape(f'{f.text!r}: {f.why}')}")
            else:
                print(f"{name}:{f.line}:{f.col}: {f.level}: {f.text!r}: {f.why}")
    print(f"{errors} error(s), {warnings} warning(s) in {len(a.files)} file(s)", file=sys.stderr)
    return 1 if errors or (a.strict and warnings) else 0


def cmd_brief(a):
    b = read(a.input)
    brief.validate(b)
    if a.outline:
        save(brief.render(b), a.out)
        return 0
    answer, notes = brief.write(b, read(a.brand) if a.brand else {})
    save(brief.render(b, answer, notes), a.out)
    if notes:
        print("Still open, and listed at the top of the brief: " + "; ".join(notes), file=sys.stderr)
    return 1 if notes else 0


def cmd_report(a):
    rules = read(a.rules) if a.rules else {}
    rows, currency, dates = report.read_ads(a.ads)
    before = report.read_ads(a.previous)[0] if a.previous else None
    orders = report.read_orders(a.orders, rules.get("utm_campaigns")) if a.orders else None
    text = report.render(rows, currency, dates, before, orders, rules.get("thresholds"))
    if a.summary:
        para, invented = report.summary(text)
        if invented:
            print(f"Summary left out: it used figures that are not in the report ({', '.join(invented)})", file=sys.stderr)
        else:
            text = text.replace("## Totals", f"{para}\n\n## Totals", 1)
    save(text, a.out)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="brandops", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("check", help="check copy against the brand rules")
    p.add_argument("files", nargs="+", help="text or Markdown files, or - for standard input"); p.add_argument("--brand", required=True)
    p.add_argument("--deep", action="store_true", help="also ask a model about tone"); p.add_argument("--strict", action="store_true", help="fail on warnings too")
    p.add_argument("--format", choices=["text", "github"], default="text"); p.set_defaults(run=cmd_check)
    p = sub.add_parser("brief", help="write a campaign brief")
    p.add_argument("input"); p.add_argument("--brand"); p.add_argument("-o", "--out"); p.add_argument("--outline", action="store_true", help="dates and budget only, no model")
    p.set_defaults(run=cmd_brief)
    p = sub.add_parser("report", help="weekly report from an Ads Manager export")
    p.add_argument("ads"); p.add_argument("--previous"); p.add_argument("--orders", help="Shopify order export"); p.add_argument("--rules")
    p.add_argument("--summary", action="store_true", help="add an opening paragraph written by a model"); p.add_argument("-o", "--out"); p.set_defaults(run=cmd_report)
    a = ap.parse_args(argv)
    try:
        return a.run(a)
    except (ValueError, OSError, ProviderError, yaml.YAMLError) as err:
        print(err, file=sys.stderr)
        return 2
