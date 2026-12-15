"""Command-line entry point."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__, fixer
from .checks import REGISTRY
from .report import badge_json, render_markdown, render_text, run
from .sources import LocalSource, SourceError, load

EPILOG = """examples:
  starworthy .                         audit the current folder
  starworthy vallomar/starworthy       audit any public GitHub repo
  starworthy . --fix                   scaffold missing LICENSE, CI, templates…
  starworthy . --min-score 80          fail (exit 1) below 80 — use in CI
  starworthy owner/repo --format md    Markdown report for a PR comment
  starworthy . --badge badge.json      write a shields.io endpoint badge
"""


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="starworthy",
        description="Score how ready a repository is to earn GitHub stars — and fix it.",
        epilog=EPILOG, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("targets", nargs="*", default=["."],
                   help="folder, owner/repo, or GitHub URL (default: .)")
    p.add_argument("-f", "--format", choices=["text", "json", "md"], default="text")
    p.add_argument("-o", "--output", help="write the report to this file")
    p.add_argument("--min-score", type=int, metavar="N",
                   help="exit with code 1 if any score is below N")
    p.add_argument("--fix", action="store_true", help="create missing files (local folders only)")
    p.add_argument("--dry-run", action="store_true", help="with --fix: show what would be written")
    p.add_argument("--badge", metavar="FILE", help="write a shields.io endpoint JSON badge")
    p.add_argument("--only", help="comma-separated check ids to run")
    p.add_argument("--skip", help="comma-separated check ids to skip")
    p.add_argument("--token", help="GitHub token (or set GITHUB_TOKEN) for higher rate limits")
    p.add_argument("-v", "--verbose", action="store_true", help="show details for passing checks")
    p.add_argument("--list-checks", action="store_true", help="list every check and exit")
    p.add_argument("--version", action="version", version=f"starworthy {__version__}")
    return p


def _ids(s: str | None) -> set[str] | None:
    return {x.strip() for x in s.split(",") if x.strip()} if s else None


def list_checks() -> None:
    w = max(len(c.id) for c in REGISTRY)
    for c in REGISTRY:
        flags = ("fix " if c.fixable else "    ") + ("gh" if c.remote_only else "  ")
        print(f"  {c.id:<{w}}  {c.weight:>3}  {flags}  {c.category:<15} {c.title}")


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.list_checks:
        list_checks()
        return 0

    only, skip = _ids(args.only), _ids(args.skip)
    known = {c.id for c in REGISTRY}
    for bad in (only or set()) | (skip or set()):
        if bad not in known:
            print(f"starworthy: unknown check id '{bad}' (see --list-checks)", file=sys.stderr)
            return 2

    reports, chunks, exit_code = [], [], 0
    for target in args.targets:
        try:
            src = load(target, token=args.token)
        except SourceError as e:
            print(f"starworthy: {e}", file=sys.stderr)
            exit_code = 2
            continue
        rep = run(src, only=only, skip=skip)

        if args.fix:
            if not isinstance(src, LocalSource):
                print("starworthy: --fix only works on local folders "
                      "(clone the repo first).", file=sys.stderr)
            else:
                files = fixer.plan(src, {r.check.id for r in rep.failed})
                if not files:
                    print("Nothing to scaffold — every fixable check already passes.")
                elif args.dry_run:
                    print("Would create:\n" + "\n".join(f"  + {f}" for f in files))
                else:
                    written = fixer.apply(src, files)
                    print("Created:\n" + "\n".join(f"  + {f}" for f in written))
                    src = LocalSource(src.root)
                    rep = run(src, only=only, skip=skip)
        reports.append(rep)

        if args.format == "text" and not args.output:
            render_text(rep, verbose=args.verbose)
        elif args.format == "md":
            chunks.append(render_markdown(rep))
        elif args.format == "text":
            import io
            buf = io.StringIO()
            render_text(rep, stream=buf, verbose=args.verbose)
            chunks.append(buf.getvalue())

        if args.min_score is not None and rep.score < args.min_score:
            exit_code = exit_code or 1

    if args.format == "json":
        data = [r.to_dict() for r in reports]
        chunks.append(json.dumps(data[0] if len(data) == 1 else data, indent=2) + "\n")

    if chunks:
        body = "\n".join(chunks)
        if args.output:
            Path(args.output).write_text(body, encoding="utf-8")
        else:
            sys.stdout.write(body)

    if args.badge and reports:
        Path(args.badge).write_text(badge_json(reports[0]), encoding="utf-8")

    if args.min_score is not None and exit_code == 1:
        low = ", ".join(f"{r.target}={r.score}" for r in reports if r.score < args.min_score)
        print(f"starworthy: score below {args.min_score}: {low}", file=sys.stderr)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
