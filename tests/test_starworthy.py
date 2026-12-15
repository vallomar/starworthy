import json

import pytest

from starworthy import checks, cli, fixer
from starworthy.report import badge_json, render_markdown, run
from starworthy.sources import LocalSource, SourceError, load, parse_github_target

from .conftest import make


def by_id(rep):
    return {r.check.id: r for r in rep.results}


def test_weights_sum_to_100():
    assert sum(c.weight for c in checks.REGISTRY) == 100
    assert len({c.id for c in checks.REGISTRY}) == len(checks.REGISTRY)


def test_great_repo_scores_100(great_repo):
    rep = run(LocalSource(great_repo))
    failed = [r.check.id for r in rep.failed]
    assert failed == []
    assert rep.score == 100
    assert rep.grade[0] == "S"


def test_remote_only_checks_skipped_locally(great_repo):
    rep = run(LocalSource(great_repo))
    ids = by_id(rep)
    for cid in ("description", "topics", "homepage"):
        assert ids[cid].passed is None


def test_empty_repo_scores_low(empty_repo):
    rep = run(LocalSource(empty_repo))
    assert rep.score < 15
    assert rep.grade[0] == "D"
    assert rep.failed[0].check.weight >= rep.failed[-1].check.weight


def test_secret_detection(tmp_path):
    root = make(tmp_path / "leaky", {".env": "KEY=1", ".env.example": "KEY=", "a/id_rsa": "x"})
    r = by_id(run(LocalSource(root)))["secrets"]
    assert r.passed is False
    assert ".env" in r.detail and "id_rsa" in r.detail and "example" not in r.detail


def test_skip_dirs_ignored(tmp_path):
    root = make(tmp_path / "nm", {"node_modules/pkg/LICENSE": "x", "index.js": "x"})
    assert by_id(run(LocalSource(root)))["license"].passed is False


@pytest.mark.parametrize("text,words", [("hello world", 2), ("```\ncode code\n```\nhi there", 2)])
def test_word_count(text, words):
    assert checks.word_count(text) == words


def test_headings_setext_and_atx():
    assert checks.headings("Title\n=====\n\n## Install\n") == ["title", "install"]


@pytest.mark.parametrize("target,expected", [
    ("https://github.com/vallomar/starworthy", ("vallomar", "starworthy")),
    ("github.com/a-b/c.d.git", ("a-b", "c.d")),
    ("http://www.github.com/x/y/", ("x", "y")),
    ("not a url", None),
])
def test_parse_github_target(target, expected):
    assert parse_github_target(target) == expected


def test_load_rejects_garbage():
    with pytest.raises(SourceError):
        load("definitely not/a/valid target")


def test_fix_creates_files_and_raises_score(empty_repo):
    src = LocalSource(empty_repo)
    before = run(src)
    files = fixer.plan(src, {r.check.id for r in before.failed})
    assert "LICENSE" in files and ".github/workflows/ci.yml" in files
    fixer.apply(src, files)
    after = run(LocalSource(empty_repo))
    assert after.score > before.score + 40


def test_fix_never_overwrites(great_repo):
    (great_repo / "LICENSE").write_text("mine")
    files = fixer.plan(LocalSource(great_repo), {"license"})
    assert files == {}
    assert (great_repo / "LICENSE").read_text() == "mine"


def test_detect_stack():
    assert fixer.detect_stack(["package.json"]) == "node"
    assert fixer.detect_stack(["pyproject.toml"]) == "python"
    assert fixer.detect_stack(["go.mod"]) == "go"
    assert fixer.detect_stack(["x.txt"]) == "generic"


def test_badge_and_markdown(great_repo):
    rep = run(LocalSource(great_repo))
    badge = json.loads(badge_json(rep))
    assert badge["schemaVersion"] == 1 and badge["message"].startswith("100/100")
    md = render_markdown(rep)
    assert "Score: 100/100" in md and "| ✅ |" in md


class FakeRemote:
    is_remote = True
    name = "o/r"
    paths = ["README.md"]
    meta = {"description": "A really useful tool", "topics": ["a", "b", "c"],
            "homepage": "", "license": {"spdx_id": "MIT"}, "_releases": 2}

    def read(self, path):
        return "# hi" if path == "README.md" else ""


def test_remote_metadata_checks():
    ids = by_id(run(FakeRemote()))
    assert ids["description"].passed and ids["topics"].passed
    assert ids["homepage"].passed is False
    assert ids["license"].passed  # via API spdx even without file
    assert ids["changelog"].passed  # via releases


# ------------------------------------------------------------------ CLI

def test_cli_json(great_repo, capsys):
    assert cli.main([str(great_repo), "--format", "json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["score"] == 100 and data["grade"] == "S"


def test_cli_min_score_fails(empty_repo, capsys):
    assert cli.main([str(empty_repo), "--min-score", "50"]) == 1
    assert "below 50" in capsys.readouterr().err


def test_cli_fix_dry_run_writes_nothing(empty_repo, capsys):
    cli.main([str(empty_repo), "--fix", "--dry-run"])
    assert "Would create" in capsys.readouterr().out
    assert not (empty_repo / "LICENSE").exists()


def test_cli_badge_and_output(great_repo, tmp_path):
    out, badge = tmp_path / "r.md", tmp_path / "b.json"
    assert cli.main([str(great_repo), "-f", "md", "-o", str(out), "--badge", str(badge)]) == 0
    assert "starworthy report" in out.read_text()
    assert json.loads(badge.read_text())["label"] == "starworthy"


def test_cli_unknown_check(great_repo, capsys):
    assert cli.main([str(great_repo), "--only", "nope"]) == 2


def test_cli_only(great_repo, capsys):
    cli.main([str(great_repo), "--only", "license,readme", "-f", "json"])
    data = json.loads(capsys.readouterr().out)
    assert {c["id"] for c in data["checks"]} == {"license", "readme"}


def test_cli_list_checks(capsys):
    assert cli.main(["--list-checks"]) == 0
    assert "secrets" in capsys.readouterr().out
