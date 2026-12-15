"""Run checks, compute the score, and render it as text, JSON, Markdown or a badge."""

from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass

from . import __version__
from .checks import CATEGORIES, REGISTRY, Result

GRADES = [(90, "S", "star-worthy"), (80, "A", "great"), (65, "B", "good"),
          (50, "C", "needs work"), (0, "D", "not ready")]
BADGE_COLORS = {"S": "brightgreen", "A": "green", "B": "yellowgreen", "C": "orange", "D": "red"}


@dataclass
class Report:
    target: str
    remote: bool
    results: list[Result]

    @property
    def applicable(self) -> list[Result]:
        return [r for r in self.results if r.passed is not None]

    @property
    def score(self) -> int:
        total = sum(r.check.weight for r in self.applicable)
        got = sum(r.points for r in self.applicable)
        return round(100 * got / total) if total else 0

    @property
    def grade(self) -> tuple[str, str]:
        s = self.score
        for floor, letter, label in GRADES:
            if s >= floor:
                return letter, label
        return "D", "not ready"

    @property
    def failed(self) -> list[Result]:
        return sorted((r for r in self.applicable if not r.passed),
                      key=lambda r: -r.check.weight)

    def to_dict(self) -> dict:
        letter, label = self.grade
        return {
            "tool": "starworthy", "version": __version__, "target": self.target,
            "score": self.score, "grade": letter, "verdict": label,
            "checks": [{
                "id": r.check.id, "title": r.check.title, "category": r.check.category,
                "weight": r.check.weight,
                "status": "skip" if r.passed is None else ("pass" if r.passed else "fail"),
                "detail": r.detail, "tip": r.check.tip,
            } for r in self.results],
        }


def run(source, only: set[str] | None = None, skip: set[str] | None = None) -> Report:
    results = []
    for c in REGISTRY:
        if (only and c.id not in only) or (skip and c.id in skip):
            continue
        if c.remote_only and not source.is_remote:
            results.append(Result(c, None, "GitHub-only check (run on owner/repo)"))
            continue
        try:
            passed, detail = c.fn(source)
        except Exception as e:  # a buggy check must never kill the whole audit
            passed, detail = False, f"check error: {e}"
        results.append(Result(c, bool(passed), str(detail)))
    return Report(source.name, source.is_remote, results)


# ---------------------------------------------------------------- text

def _color_enabled(stream) -> bool:
    return stream.isatty() and os.environ.get("NO_COLOR") is None and os.environ.get("TERM") != "dumb"


class _C:
    def __init__(self, on: bool):
        self.on = on

    def __call__(self, code: str, s: str) -> str:
        return f"\033[{code}m{s}\033[0m" if self.on else s


def _bar(score: int, width: int = 30) -> str:
    filled = round(width * score / 100)
    return "█" * filled + "░" * (width - filled)


def render_text(rep: Report, stream=sys.stdout, verbose: bool = False) -> str:
    c = _C(_color_enabled(stream))
    letter, label = rep.grade
    gcol = {"S": "1;32", "A": "32", "B": "33", "C": "33", "D": "31"}[letter]
    out = ["", c("1", f"  ⭐ starworthy  ·  {rep.target}"), ""]
    out.append(f"  {c(gcol, _bar(rep.score))}  {c('1;' + gcol, f'{rep.score}/100')}  "
               f"grade {c('1;' + gcol, letter)} — {label}")
    out.append("")
    for cat in CATEGORIES:
        rows = [r for r in rep.results if r.check.category == cat]
        if not rows:
            continue
        got = sum(r.points for r in rows if r.passed is not None)
        tot = sum(r.check.weight for r in rows if r.passed is not None)
        out.append(c("1", f"  {cat}") + c("2", f"  {got:g}/{tot}" if tot else "  skipped"))
        for r in rows:
            if r.passed is None:
                mark, title = c("2", "–"), c("2", r.check.title)
            elif r.passed:
                mark, title = c("32", "✔"), r.check.title
            else:
                mark, title = c("31", "✘"), r.check.title
            line = f"    {mark} {title}"
            if verbose or r.passed is False:
                line += c("2", f"  ({r.detail})")
            out.append(line)
        out.append("")
    if rep.failed:
        out.append(c("1", "  Top fixes"))
        for i, r in enumerate(rep.failed[:5], 1):
            fx = c("36", "  [auto-fixable]") if r.check.fixable and not rep.remote else ""
            out.append(f"    {i}. {r.check.tip}" + c("2", f"  +{r.check.weight}") + fx)
        if not rep.remote and any(r.check.fixable for r in rep.failed):
            out.append(c("2", "\n    Run `starworthy . --fix` to scaffold the missing files."))
        out.append("")
    text = "\n".join(out)
    stream.write(text + "\n")
    return text


# ---------------------------------------------------------------- markdown / badge

def render_markdown(rep: Report) -> str:
    letter, label = rep.grade
    lines = [f"## ⭐ starworthy report — `{rep.target}`", "",
             f"**Score: {rep.score}/100 · Grade {letter} ({label})**", "",
             "| | Check | Category | Points | Detail |", "|---|---|---|---|---|"]
    for r in rep.results:
        icon = "➖" if r.passed is None else ("✅" if r.passed else "❌")
        pts = "–" if r.passed is None else f"{r.points:g}/{r.check.weight}"
        lines.append(f"| {icon} | {r.check.title} | {r.check.category} | {pts} | "
                     f"{r.detail.replace('|', '/')} |")
    if rep.failed:
        lines += ["", "### Top fixes", ""]
        lines += [f"{i}. {r.check.tip} (+{r.check.weight})" for i, r in enumerate(rep.failed[:5], 1)]
    lines += ["", "<sub>Generated by [starworthy](https://github.com/vallomar/starworthy)</sub>"]
    return "\n".join(lines) + "\n"


def badge_json(rep: Report) -> str:
    """shields.io endpoint format: https://shields.io/badges/endpoint-badge"""
    letter, _ = rep.grade
    return json.dumps({"schemaVersion": 1, "label": "starworthy",
                       "message": f"{rep.score}/100 · {letter}",
                       "color": BADGE_COLORS[letter]}, indent=2) + "\n"
