<div align="center">

# ⭐ starworthy

**Is your repo ready for stars? Find out in 2 seconds, then fix it in one command.**

[![CI](https://github.com/vallomar/starworthy/actions/workflows/ci.yml/badge.svg)](https://github.com/vallomar/starworthy/actions/workflows/ci.yml)
[![starworthy](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/vallomar/starworthy/main/.github/starworthy-badge.json)](https://github.com/vallomar/starworthy)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue)](pyproject.toml)
[![Zero dependencies](https://img.shields.io/badge/dependencies-0-brightgreen)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/license-MIT-yellow)](LICENSE)

<img src="docs/demo.svg" alt="starworthy terminal report" width="760">

</div>

---

You built something good. Then you pushed it, and nobody starred it.

Most of the time the code isn't the problem. The repo is missing what visitors check
in their first ten seconds: a README that explains things, a screenshot, a license, CI,
tests, topics. **starworthy** runs 21 checks on what people look at before they
star, fork or depend on a project. It gives you a score out of 100, tells you which fixes
are worth the most points, and **writes the boring files for you**.

- 🔍 **Audits local folders or any public GitHub repo** (`owner/repo` or a URL)
- 🛠️ **`--fix`** scaffolds LICENSE, CONTRIBUTING, Code of Conduct, SECURITY, issue/PR templates, CHANGELOG, `.gitignore` and a CI workflow suited to your stack (Python, Node, Go, Rust). Existing files are never overwritten.
- 🚦 **CI gate** with `--min-score`, so a repo can't slip below your bar
- 🏷️ **Self-updating badge** (shields.io endpoint) to show off your grade
- 🔐 **Catches committed secrets** (`.env`, private keys, service-account JSON)
- 📦 **Zero dependencies.** Pure Python standard library, runs anywhere Python 3.10+ runs.

## Table of contents

- [Quick start](#quick-start)
- [Usage](#usage)
- [GitHub Action](#github-action)
- [Add the badge](#add-the-badge)
- [What gets checked](#what-gets-checked)
- [Scoring](#scoring)
- [FAQ](#faq)
- [Contributing](#contributing)
- [License](#license)

## Quick start

```bash
pip install git+https://github.com/vallomar/starworthy.git

starworthy .                    # audit the current repo
starworthy . --fix              # create the missing files
starworthy torvalds/linux       # audit any public GitHub repo
```

No install needed if you only want to try it:

```bash
git clone https://github.com/vallomar/starworthy && cd starworthy
python -m starworthy /path/to/your/repo
```

## Usage

```text
starworthy [targets ...] [options]

targets             folder, owner/repo, or GitHub URL (default: .)
-f, --format        text | json | md            (default: text)
-o, --output FILE   write the report to a file
--min-score N       exit 1 if a score is below N (CI gate)
--fix               create missing files (local folders only)
--dry-run           with --fix, list files without writing them
--badge FILE        write a shields.io endpoint badge JSON
--only / --skip     comma-separated check ids
--token TOKEN       GitHub token (or GITHUB_TOKEN env var)
-v, --verbose       show details for passing checks too
--list-checks       print every check with its weight
```

### Recipes

**Audit several repos at once and compare them**

```bash
starworthy vallomar/project-a vallomar/project-b -f json | jq '.[] | {target, score}'
```

**Preview what `--fix` would create**

```bash
starworthy . --fix --dry-run
```

**Markdown report for a PR comment or wiki page**

```bash
starworthy . -f md -o STARWORTHY.md
```

**Only check the README**

```bash
starworthy . --only readme,readme_depth,readme_install,readme_usage,readme_badges,readme_visual
```

Remote checks use the public GitHub API, which allows 60 requests per hour without a token.
Each audit uses about 3. Set `GITHUB_TOKEN` to raise the limit or to audit private repos.

## GitHub Action

Add the score to every pull request's job summary, and fail the build if it drops:

```yaml
# .github/workflows/starworthy.yml
name: starworthy
on: [push, pull_request]

jobs:
  audit:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v5
      - uses: vallomar/starworthy@v1.0.0
        id: sw
        with:
          min-score: 70        # 0 = never fail
      - run: echo "Score ${{ steps.sw.outputs.score }} (grade ${{ steps.sw.outputs.grade }})"
```

| Input       | Default | Description                                         |
|-------------|---------|-----------------------------------------------------|
| `path`      | `.`     | Folder to audit                                     |
| `min-score` | `0`     | Fail the job below this score                       |
| `badge`     | `""`    | Write a badge JSON to this path                     |
| `summary`   | `true`  | Append the Markdown report to the job summary       |

| Output  | Description           |
|---------|-----------------------|
| `score` | 0–100                 |
| `grade` | `S`, `A`, `B`, `C`, `D` |

## Add the badge

1. Generate the badge file and commit it:

   ```bash
   starworthy . --badge .github/starworthy-badge.json
   ```

2. Put this in your README (change `OWNER/REPO`):

   ```markdown
   [![starworthy](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/OWNER/REPO/main/.github/starworthy-badge.json)](https://github.com/vallomar/starworthy)
   ```

To keep the badge up to date automatically, set `badge: .github/starworthy-badge.json` in the
Action and commit the file from your workflow.

## What gets checked

| Category | Check | Points | Auto-fix |
|---|---|---:|:---:|
| **README** | README exists | 8 | ✅ |
| | 300+ words of real content | 5 | |
| | Install / quick-start section | 5 | |
| | Usage with code examples | 6 | |
| | Status badges | 3 | |
| | Screenshot, GIF or diagram | 5 | |
| | 4+ headings | 3 | |
| **Community** | LICENSE | 10 | ✅ |
| | CONTRIBUTING | 5 | ✅ |
| | Code of Conduct | 3 | ✅ |
| | SECURITY policy | 2 | ✅ |
| | Issue templates | 4 | ✅ |
| | Pull-request template | 2 | ✅ |
| **Quality** | Continuous integration | 8 | ✅ |
| | Automated tests | 8 | |
| | `.gitignore` | 3 | ✅ |
| | CHANGELOG or GitHub Releases | 4 | ✅ |
| **Discoverability** | Repo description *(GitHub only)* | 5 | |
| | 3+ topics *(GitHub only)* | 5 | |
| | Homepage / demo link *(GitHub only)* | 2 | |
| **Safety** | No committed secret files | 4 | |

Run `starworthy --list-checks` to print the list with check ids.

## Scoring

The weights add up to **100**. Checks that can't apply are skipped, and the score is
scaled to the checks that ran. For example, a local folder has no GitHub description,
so it isn't marked down for one.

| Score | Grade | Verdict |
|---|:---:|---|
| 90–100 | **S** | star-worthy |
| 80–89 | **A** | great |
| 65–79 | **B** | good |
| 50–64 | **C** | needs work |
| 0–49 | **D** | not ready |

## FAQ

**Will a high score get me stars?**
No tool can promise that. Stars come from building something useful. A high score means
nothing *stops* people from starring: they can see what the project does, trust it, and try it
in a minute.

**Does `--fix` overwrite my files?**
Never. It only creates files that don't exist yet. Run `--dry-run` first if you want to see the list.

**Why Python with no dependencies?**
So `pip install` is instant and the GitHub Action needs no setup. It also runs on a fresh
CI runner or a school lab machine without any trouble.

**Can I add my own checks?**
Yes. A check is a decorated function in [`src/starworthy/checks.py`](src/starworthy/checks.py).
See [CONTRIBUTING.md](CONTRIBUTING.md).

## Contributing

Issues and pull requests are very welcome, especially new checks, smarter README analysis
and support for GitLab or Codeberg. Read [CONTRIBUTING.md](CONTRIBUTING.md) to get started.

If starworthy helped your repo, **give it a ⭐**. That's how other developers find it.

## License

[MIT](LICENSE) © 2026 Omar ([@vallomar](https://github.com/vallomar)) · Built in Nouakchott 🇲🇷
