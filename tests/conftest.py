import textwrap
from pathlib import Path

import pytest

GOOD_README = textwrap.dedent("""\
    # demo

    [![CI](https://img.shields.io/badge/ci-passing-green)](x)

    ![demo](docs/demo.gif)

    ## Features
    {filler}

    ## Installation
    ```bash
    pip install demo
    ```

    ## Usage
    ```bash
    demo run
    ```

    ## License
    MIT
    """).format(filler=" ".join(["word"] * 320))


def make(root: Path, files: dict[str, str]) -> Path:
    for rel, content in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
    return root


@pytest.fixture
def empty_repo(tmp_path):
    return make(tmp_path / "empty", {"main.py": "print('hi')\n"})


@pytest.fixture
def great_repo(tmp_path):
    return make(tmp_path / "great", {
        "README.md": GOOD_README,
        "LICENSE": "MIT License",
        "CONTRIBUTING.md": "x", "CODE_OF_CONDUCT.md": "x", "SECURITY.md": "x",
        ".github/ISSUE_TEMPLATE/bug.md": "x",
        ".github/pull_request_template.md": "x",
        ".github/workflows/ci.yml": "name: CI",
        "tests/test_x.py": "def test(): pass",
        ".gitignore": ".env",
        "CHANGELOG.md": "# Changelog",
        "pyproject.toml": "[project]",
    })
