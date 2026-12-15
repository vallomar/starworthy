"""The rulebook. Each check looks at one thing people notice before starring a repo.

Weights add up to 100. Checks that need GitHub metadata (description, topics,
homepage) are skipped for local folders and the score is rescaled to what was
actually checked, so a local run is never penalised for things it cannot see.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable

CATEGORIES = ("README", "Community", "Quality", "Discoverability", "Safety")


@dataclass
class Result:
    check: "Check"
    passed: bool | None  # None = skipped (not applicable)
    detail: str = ""

    @property
    def points(self) -> float:
        return self.check.weight if self.passed else 0.0


@dataclass
class Check:
    id: str
    title: str
    category: str
    weight: int
    tip: str
    fn: Callable = field(repr=False)
    remote_only: bool = False
    fixable: bool = False


REGISTRY: list[Check] = []


def check(id, title, category, weight, tip, remote_only=False, fixable=False):
    def deco(fn):
        REGISTRY.append(Check(id, title, category, weight, tip, fn, remote_only, fixable))
        return fn
    return deco


# ---------------------------------------------------------------- helpers

def _root_files(src) -> dict[str, str]:
    """lower-case root (and .github/, docs/) filename -> real path."""
    out = {}
    for p in src.paths:
        parts = p.split("/")
        if len(parts) == 1 or (len(parts) == 2 and parts[0] in (".github", "docs")):
            out.setdefault(parts[-1].lower(), p)
    return out


def find_file(src, *stems: str) -> str | None:
    files = _root_files(src)
    for stem in stems:
        for name, real in files.items():
            if name == stem or name.split(".")[0] == stem:
                return real
    return None


def readme_text(src) -> str:
    path = find_file(src, "readme")
    return src.read(path) if path else ""


HEADING = re.compile(r"^\s{0,3}#{1,6}\s+(.+)$|^(.+)\n[=-]{3,}\s*$", re.M)
CODE_BLOCK = re.compile(r"```|^ {4}\S", re.M)
IMAGE = re.compile(r"!\[[^\]]*\]\([^)]+\)|<img\s|<picture|\.(?:gif|png|jpe?g|svg|webp)\b", re.I)
BADGE = re.compile(r"shields\.io|badge\.svg|badgen\.net|/badge/|img\.shields", re.I)


def headings(text: str) -> list[str]:
    return [(a or b).strip().lower() for a, b in HEADING.findall(text)]


def word_count(text: str) -> int:
    text = re.sub(r"```.*?```", " ", text, flags=re.S)
    text = re.sub(r"<[^>]+>|\[([^\]]*)\]\([^)]*\)", r" \1 ", text)
    return len(re.findall(r"[^\W_]{2,}", text, flags=re.UNICODE))


def has_section(text: str, *words: str) -> bool:
    return any(any(w in h for w in words) for h in headings(text))


# ---------------------------------------------------------------- README (35)

@check("readme", "Has a README", "README", 8,
       "Add a README.md. It is the landing page of your repo — no README, no stars.",
       fixable=True)
def _readme(src):
    p = find_file(src, "readme")
    return (p is not None, p or "no README found")


@check("readme_depth", "README is substantial (300+ words)", "README", 5,
       "Explain what it does, why it exists, and how to use it. Aim for 300+ words.")
def _readme_depth(src):
    n = word_count(readme_text(src))
    return (n >= 300, f"{n} words")


@check("readme_install", "README has install / getting-started section", "README", 5,
       "Add a '## Installation' or '## Quick start' heading with copy-paste commands.")
def _readme_install(src):
    t = readme_text(src)
    ok = has_section(t, "install", "getting started", "quick start", "quickstart", "setup", "set up")
    return (ok, "found" if ok else "no install / quick start heading")


@check("readme_usage", "README shows usage with code examples", "README", 6,
       "Show real commands or code in fenced ``` blocks so people can try it in 30 seconds.")
def _readme_usage(src):
    t = readme_text(src)
    blocks = len(re.findall(r"```", t)) // 2
    ok = blocks >= 1 and (has_section(t, "usage", "example", "how to", "demo", "api") or blocks >= 2)
    return (ok, f"{blocks} code block(s)")


@check("readme_badges", "README has status badges", "README", 3,
       "Add a few shields.io badges (CI, license, version). They signal a maintained project.")
def _readme_badges(src):
    n = len(BADGE.findall(readme_text(src)))
    return (n >= 1, f"{n} badge(s)")


@check("readme_visual", "README has a screenshot, GIF or diagram", "README", 5,
       "A demo GIF or screenshot near the top is the single biggest star driver.")
def _readme_visual(src):
    ok = bool(IMAGE.search(re.sub(BADGE, "", readme_text(src))))
    return (ok, "found" if ok else "no images")


@check("readme_structure", "README is well structured (4+ headings)", "README", 3,
       "Break the README into sections: Features, Install, Usage, Contributing, License.")
def _readme_structure(src):
    n = len(headings(readme_text(src)))
    return (n >= 4, f"{n} heading(s)")


# ---------------------------------------------------------------- Community (26)

@check("license", "Has a LICENSE", "Community", 10,
       "Without a license nobody can legally use your code. MIT is the common default.",
       fixable=True)
def _license(src):
    p = find_file(src, "license", "licence", "copying")
    spdx = (src.meta.get("license") or {}).get("spdx_id") if src.is_remote else None
    return (p is not None or bool(spdx and spdx != "NOASSERTION"), p or spdx or "missing")


@check("contributing", "Has CONTRIBUTING guide", "Community", 5,
       "A CONTRIBUTING.md turns visitors into contributors.", fixable=True)
def _contributing(src):
    p = find_file(src, "contributing")
    return (p is not None, p or "missing")


@check("conduct", "Has a Code of Conduct", "Community", 3,
       "Add CODE_OF_CONDUCT.md so contributors know the ground rules.", fixable=True)
def _conduct(src):
    p = find_file(src, "code_of_conduct", "code-of-conduct")
    return (p is not None, p or "missing")


@check("security", "Has a security policy", "Community", 2,
       "Add SECURITY.md describing how to report vulnerabilities privately.", fixable=True)
def _security(src):
    p = find_file(src, "security")
    return (p is not None, p or "missing")


@check("issue_templates", "Has issue templates", "Community", 4,
       "Add .github/ISSUE_TEMPLATE/ with bug and feature templates.", fixable=True)
def _issue_templates(src):
    n = sum(1 for p in src.paths if p.lower().startswith(".github/issue_template"))
    n += sum(1 for p in src.paths if p.lower() in (".github/issue_template.md", "issue_template.md"))
    return (n >= 1, f"{n} template(s)")


@check("pr_template", "Has a pull-request template", "Community", 2,
       "Add .github/pull_request_template.md with a short checklist.", fixable=True)
def _pr_template(src):
    ok = any("pull_request_template" in p.lower() for p in src.paths)
    return (ok, "found" if ok else "missing")


# ---------------------------------------------------------------- Quality (23)

CI_PATTERNS = (".github/workflows/", ".gitlab-ci.yml", ".travis.yml", ".circleci/",
               "azure-pipelines.yml", "jenkinsfile", ".drone.yml")


@check("ci", "Has continuous integration", "Quality", 8,
       "Add a GitHub Actions workflow that runs your tests on every push.", fixable=True)
def _ci(src):
    hits = [p for p in src.paths
            if any(p.lower().startswith(c) or p.lower() == c for c in CI_PATTERNS)
            and not p.lower().endswith(".md")]
    return (bool(hits), f"{len(hits)} pipeline file(s)")


TEST_FILE = re.compile(
    r"(^|/)(tests?|__tests__|spec|specs)/|(^|/)test_[^/]+\.py$|_test\.(py|go|rs)$|"
    r"\.(test|spec)\.[jt]sx?$|Tests?\.(java|kt|cs|swift)$", re.I)


@check("tests", "Has automated tests", "Quality", 8,
       "Add a tests/ folder. Tests tell users the code is safe to depend on.")
def _tests(src):
    n = sum(1 for p in src.paths if TEST_FILE.search(p))
    return (n >= 1, f"{n} test file(s)")


@check("gitignore", "Has a .gitignore", "Quality", 3,
       "Add a .gitignore so build output and secrets never get committed.", fixable=True)
def _gitignore(src):
    ok = ".gitignore" in src.paths
    return (ok, "found" if ok else "missing")


@check("changelog", "Has a changelog or releases", "Quality", 4,
       "Keep a CHANGELOG.md or publish GitHub Releases so users can follow progress.",
       fixable=True)
def _changelog(src):
    p = find_file(src, "changelog", "changes", "history", "releases")
    rel = src.meta.get("_releases", 0) if src.is_remote else 0
    return (p is not None or rel > 0, p or (f"{rel} release(s)" if rel else "missing"))


# ---------------------------------------------------------------- Discoverability (12)

@check("description", "Repo has a description", "Discoverability", 5,
       "Set a one-line description in the repo's About box (gear icon on GitHub).",
       remote_only=True)
def _description(src):
    d = (src.meta.get("description") or "").strip()
    return (len(d) >= 10, d[:60] or "empty")


@check("topics", "Repo has 3+ topics", "Discoverability", 5,
       "Add topics (About → gear icon). They put you in GitHub search and topic pages.",
       remote_only=True)
def _topics(src):
    t = src.meta.get("topics") or []
    return (len(t) >= 3, ", ".join(t[:6]) or "none")


@check("homepage", "Repo links a homepage or demo", "Discoverability", 2,
       "Link a live demo or docs site in the About box.", remote_only=True)
def _homepage(src):
    h = (src.meta.get("homepage") or "").strip()
    return (bool(h), h or "none")


# ---------------------------------------------------------------- Safety (4)

SECRET_FILES = re.compile(
    r"(^|/)(\.env(\.(local|prod|production|dev|development))?|id_rsa|id_ed25519|"
    r"credentials\.json|service[-_]account.*\.json|\.npmrc|\.pypirc)$|\.(pem|p12|pfx|key)$",
    re.I)


@check("secrets", "No committed secret files", "Safety", 4,
       "Remove .env / key files from git history and rotate those secrets NOW.")
def _secrets(src):
    hits = [p for p in src.paths if SECRET_FILES.search(p)
            and not re.search(r"example|sample|template|dist|test", p, re.I)]
    return (not hits, ", ".join(hits[:3]) + (" …" if len(hits) > 3 else "") if hits else "clean")


assert sum(c.weight for c in REGISTRY) == 100, "check weights must add up to 100"
