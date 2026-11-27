"""Command-line interface for diffstat."""

from __future__ import annotations

import argparse
import json
import sys
from typing import List, Optional

from . import __version__
from .core import group_by_extension, parse_unified_diff, render_summary


def _read_patch(path: Optional[str]) -> str:
    if path and path != "-":
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            return fh.read()
    if not sys.stdin.isatty():
        return sys.stdin.read()
    raise ValueError("No patch file provided and stdin is empty")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="diffstat",
        description="Summarize unified diffs and git patches.",
    )
    parser.add_argument("--version", action="version", version=f"diffstat {__version__}")
    parser.add_argument("--json", action="store_true", help="Output JSON")

    sub = parser.add_subparsers(dest="command", required=True)

    p_sum = sub.add_parser("summary", help="Per-file diffstat bar summary")
    p_sum.add_argument("patch", nargs="?", default=None, help="Patch file (reads stdin if omitted)")
    p_sum.add_argument("--sort", choices=["order", "churn", "added", "removed", "name"], default="order")
    p_sum.add_argument("--width", type=int, default=28, help="Bar width (default: 28)")

    p_ext = sub.add_parser("ext", help="Breakdown of changes by file extension")
    p_ext.add_argument("patch", nargs="?", default=None, help="Patch file (reads stdin if omitted)")

    p_hot = sub.add_parser("hotspots", help="List largest modified hunks")
    p_hot.add_argument("patch", nargs="?", default=None, help="Patch file (reads stdin if omitted)")
    p_hot.add_argument("--top", type=int, default=10, help="Number of hunks to display")

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    try:
        text = _read_patch(args.patch)
        report = parse_unified_diff(text)

        if args.command == "summary":
            if args.json:
                print(json.dumps(report.to_dict(), indent=2))
            else:
                print(render_summary(report, sort_by=args.sort, width=args.width))
            return 0

        if args.command == "ext":
            rows = group_by_extension(report)
            if args.json:
                print(json.dumps(rows, indent=2))
            else:
                for r in rows:
                    print(
                        f"{str(r['extension']):10s}  files={r['files']:3d}  "
                        f"+{r['added']:<5d}  -{r['removed']:<5d}  churn={r['churn']}"
                    )
            return 0

        if args.command == "hotspots":
            hunks = report.hotspots(limit=args.top)
            if args.json:
                print(json.dumps([h.to_dict() for h in hunks], indent=2))
            else:
                for h in hunks:
                    ctx = f"  ({h.header})" if h.header else ""
                    print(f"{h.file_path}:{h.new_start}  +{h.added}/-{h.removed} (churn {h.churn}){ctx}")
            return 0

    except (OSError, ValueError) as exc:
        if args.json:
            print(json.dumps({"error": str(exc)}), file=sys.stderr)
        else:
            print(f"error: {exc}", file=sys.stderr)
        return 2

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
