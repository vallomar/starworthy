# Contributing to starworthy

Thanks for helping make more repos star-worthy! ⭐

## Development setup

```bash
git clone https://github.com/vallomar/starworthy && cd starworthy
python -m venv .venv && source .venv/bin/activate
pip install -e . pytest
pytest
```

The package uses only the Python standard library. Please keep it that way, because
zero dependencies is one of its main features.

## Adding a check

Checks live in [`src/starworthy/checks.py`](src/starworthy/checks.py). Each one is a function
that takes a `source` and returns `(passed, detail)`:

```python
@check("funding", "Has a FUNDING.yml", "Community", 2,
       "Add .github/FUNDING.yml so fans can sponsor you.")
def _funding(src):
    ok = ".github/FUNDING.yml" in src.paths
    return (ok, "found" if ok else "missing")
```

The weights must still add up to **100**, so take points away from another check
and explain why in your PR. If the check can be fixed automatically, set `fixable=True`
and add a template in [`fixer.py`](src/starworthy/fixer.py).

Every new check needs a test in `tests/`.

## Pull requests

1. Fork the repo and create a branch: `git checkout -b feat/my-check`
2. Make your change, add tests, and run `pytest`.
3. Run `python -m starworthy . --min-score 95`. starworthy has to pass its own audit.
4. Open a PR that explains **what** changed and **why**.
