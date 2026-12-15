"""`--fix`: scaffold the missing community and quality files in a local repo.

Never overwrites anything. Every file it writes is a sensible, editable starting
point — review them before committing.
"""

from __future__ import annotations

import datetime as _dt
import subprocess
from pathlib import Path

from .checks import find_file


def _git_name(root: Path) -> str:
    try:
        name = subprocess.run(["git", "config", "user.name"], cwd=root, capture_output=True,
                              text=True, timeout=5).stdout.strip()
        return name or "The authors"
    except (OSError, subprocess.SubprocessError):
        return "The authors"


def detect_stack(paths: list[str]) -> str:
    s = set(paths)
    if "package.json" in s:
        return "node"
    if s & {"pyproject.toml", "setup.py", "setup.cfg", "requirements.txt"}:
        return "python"
    if "go.mod" in s:
        return "go"
    if "Cargo.toml" in s:
        return "rust"
    return "generic"


MIT = """MIT License

Copyright (c) {year} {name}

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""

README = """# {project}

> One sentence on what {project} does and who it is for.

## Features

- Feature one
- Feature two

## Installation

```bash
# how to install
```

## Usage

```bash
# the smallest example that does something useful
```

## Contributing

Pull requests are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE)
"""

CONTRIBUTING = """# Contributing to {project}

Thanks for taking the time to contribute!

## Reporting bugs

Open an issue with steps to reproduce, what you expected, and what happened.

## Proposing changes

1. Fork the repo and create a branch: `git checkout -b my-change`
2. Make your change and add tests when it makes sense.
3. Run the test suite and make sure it passes.
4. Open a pull request describing **what** changed and **why**.

Small, focused pull requests get reviewed fastest.
"""

CONDUCT = """# Code of Conduct

We want this project to be welcoming to everyone.

- Be respectful and assume good intent.
- Critique ideas, not people.
- No harassment, insults or discrimination of any kind.

Maintainers may remove comments, commits or contributors that break these rules.
Report problems privately to the maintainers (see the repository profile for contact).

This document is inspired by the [Contributor Covenant](https://www.contributor-covenant.org/).
"""

SECURITY = """# Security Policy

Please **do not** open a public issue for security problems.

Report vulnerabilities privately through GitHub's
[private vulnerability reporting](../../security/advisories/new) for this repository.
We aim to acknowledge reports within 72 hours.
"""

BUG = """---
name: Bug report
about: Something is not working
labels: bug
---

**What happened?**

**Steps to reproduce**
1.
2.

**What did you expect?**

**Environment** (OS, version):
"""

FEATURE = """---
name: Feature request
about: Suggest an idea
labels: enhancement
---

**What problem would this solve?**

**What would you like to happen?**

**Alternatives you considered**
"""

PR = """## What does this change?

## Why?

## Checklist
- [ ] Tests pass locally
- [ ] Docs / README updated if needed
"""

CHANGELOG = """# Changelog

All notable changes to this project are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

- Initial public version.
"""

GITIGNORE = {
    "python": "__pycache__/\n*.py[cod]\n.venv/\nvenv/\ndist/\nbuild/\n*.egg-info/\n.pytest_cache/\n.env\n",
    "node": "node_modules/\ndist/\nbuild/\n.next/\ncoverage/\n.env\n.env.local\nnpm-debug.log*\n",
    "go": "bin/\n*.exe\n*.test\ncoverage.out\n.env\n",
    "rust": "target/\n.env\n",
    "generic": ".env\n.DS_Store\nThumbs.db\n*.log\n",
}

CI = {
    "python": """name: CI
on: [push, pull_request]
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: pip install -e . pytest || pip install -r requirements.txt pytest
      - run: pytest
""",
    "node": """name: CI
on: [push, pull_request]
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: 20
      - run: npm ci || npm install
      - run: npm test --if-present
      - run: npm run build --if-present
""",
    "go": """name: CI
on: [push, pull_request]
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-go@v5
        with:
          go-version: stable
      - run: go test ./...
""",
    "rust": """name: CI
on: [push, pull_request]
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: cargo test
""",
    "generic": """name: CI
on: [push, pull_request]
jobs:
  audit:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: vallomar/starworthy@v1.0.0
        with:
          min-score: 50
""",
}


def plan(source, failed_ids: set[str]) -> dict[str, str]:
    """Return {relative_path: content} for files that would fix failing checks."""
    root = Path(source.root)
    project = root.name
    stack = detect_stack(source.paths)
    files: dict[str, str] = {}
    if "readme" in failed_ids:
        files["README.md"] = README.format(project=project)
    if "license" in failed_ids:
        files["LICENSE"] = MIT.format(year=_dt.date.today().year, name=_git_name(root))
    if "contributing" in failed_ids:
        files["CONTRIBUTING.md"] = CONTRIBUTING.format(project=project)
    if "conduct" in failed_ids:
        files["CODE_OF_CONDUCT.md"] = CONDUCT
    if "security" in failed_ids:
        files["SECURITY.md"] = SECURITY
    if "issue_templates" in failed_ids:
        files[".github/ISSUE_TEMPLATE/bug_report.md"] = BUG
        files[".github/ISSUE_TEMPLATE/feature_request.md"] = FEATURE
    if "pr_template" in failed_ids:
        files[".github/pull_request_template.md"] = PR
    if "changelog" in failed_ids and not find_file(source, "changelog"):
        files["CHANGELOG.md"] = CHANGELOG
    if "gitignore" in failed_ids:
        files[".gitignore"] = GITIGNORE[stack]
    if "ci" in failed_ids:
        files[".github/workflows/ci.yml"] = CI[stack]
    return {p: c for p, c in files.items() if not (root / p).exists()}


def apply(source, files: dict[str, str]) -> list[str]:
    root = Path(source.root)
    written = []
    for rel, content in files.items():
        dest = root / rel
        if dest.exists():
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(content, encoding="utf-8")
        written.append(rel)
    return written
