"""Where a repository's files come from: a local folder or the GitHub API.

Both sources expose the same tiny interface so every check works on either:

    source.paths        -> list of repo-relative POSIX paths (files only)
    source.read(path)   -> file text, or "" if missing / unreadable
    source.meta         -> dict of GitHub metadata (empty for local folders)
    source.is_remote    -> bool
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path

SKIP_DIRS = {
    ".git", "node_modules", ".venv", "venv", "env", "__pycache__", "dist", "build",
    ".next", ".nuxt", "target", ".tox", ".mypy_cache", ".pytest_cache", ".idea",
    ".gradle", "vendor", "coverage", ".turbo", ".cache",
}
MAX_FILES = 20_000
MAX_READ_BYTES = 512_000

GITHUB_URL = re.compile(
    r"^(?:https?://)?(?:www\.)?github\.com/(?P<owner>[\w.-]+)/(?P<repo>[\w.-]+?)(?:\.git)?/?$"
)
SHORT_SLUG = re.compile(r"^(?P<owner>[\w.-]+)/(?P<repo>[\w.-]+)$")


class SourceError(RuntimeError):
    """Raised when a repository cannot be loaded."""


class LocalSource:
    is_remote = False

    def __init__(self, root: str | os.PathLike):
        self.root = Path(root).resolve()
        if not self.root.is_dir():
            raise SourceError(f"Not a directory: {self.root}")
        self.name = self.root.name
        self.meta: dict = {}
        self.paths = self._walk()

    def _walk(self) -> list[str]:
        out: list[str] = []
        for dirpath, dirnames, filenames in os.walk(self.root):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
            rel_dir = Path(dirpath).relative_to(self.root)
            for f in filenames:
                out.append((rel_dir / f).as_posix() if str(rel_dir) != "." else f)
                if len(out) >= MAX_FILES:
                    return sorted(out)
        return sorted(out)

    def read(self, path: str) -> str:
        p = self.root / path
        try:
            with open(p, "rb") as fh:
                return fh.read(MAX_READ_BYTES).decode("utf-8", errors="replace")
        except OSError:
            return ""


class GitHubSource:
    is_remote = True
    API = "https://api.github.com"
    RAW = "https://raw.githubusercontent.com"

    def __init__(self, owner: str, repo: str, token: str | None = None, timeout: float = 15):
        self.owner, self.repo = owner, repo
        self.name = f"{owner}/{repo}"
        self.token = token or os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
        self.timeout = timeout
        self._cache: dict[str, str] = {}

        self.meta = self._api(f"/repos/{owner}/{repo}")
        branch = self.meta.get("default_branch", "main")
        self.branch = branch
        tree = self._api(f"/repos/{owner}/{repo}/git/trees/{branch}?recursive=1")
        self.paths = sorted(
            item["path"] for item in tree.get("tree", [])
            if item.get("type") == "blob"
            and not any(part in SKIP_DIRS for part in item["path"].split("/")[:-1])
        )[:MAX_FILES]
        self.meta["_truncated_tree"] = bool(tree.get("truncated"))
        try:
            self.meta["_releases"] = len(self._api(f"/repos/{owner}/{repo}/releases?per_page=5"))
        except SourceError:
            self.meta["_releases"] = 0

    def _request(self, url: str, accept: str) -> bytes:
        headers = {"Accept": accept, "User-Agent": "starworthy"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return resp.read(MAX_READ_BYTES)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                raise SourceError(f"Not found (or private): {url}") from e
            if e.code in (403, 429) and e.headers.get("X-RateLimit-Remaining") == "0":
                raise SourceError(
                    "GitHub API rate limit hit. Set GITHUB_TOKEN to raise the limit."
                ) from e
            if e.code in (401, 403):
                raise SourceError(f"Access denied ({e.code}) for {url}. "
                                  "Check GITHUB_TOKEN, or clone the repo and run on the folder.") from e
            raise SourceError(f"GitHub API error {e.code} for {url}") from e
        except urllib.error.URLError as e:
            raise SourceError(f"Network error: {e.reason}") from e

    def _api(self, path: str):
        raw = self._request(self.API + path, "application/vnd.github+json")
        return json.loads(raw.decode("utf-8"))

    def read(self, path: str) -> str:
        if path not in self._cache:
            if path not in self.paths:
                self._cache[path] = ""
            else:
                url = f"{self.RAW}/{self.owner}/{self.repo}/{self.branch}/{path}"
                try:
                    self._cache[path] = self._request(url, "*/*").decode("utf-8", errors="replace")
                except SourceError:
                    self._cache[path] = ""
        return self._cache[path]


def parse_github_target(target: str) -> tuple[str, str] | None:
    m = GITHUB_URL.match(target.strip())
    if m:
        return m["owner"], m["repo"]
    return None


def load(target: str, token: str | None = None):
    """Return a LocalSource or GitHubSource for a path, URL or owner/repo slug."""
    if os.path.isdir(target):
        return LocalSource(target)
    gh = parse_github_target(target)
    if gh is None:
        m = SHORT_SLUG.match(target.strip())
        if m:
            gh = (m["owner"], m["repo"])
    if gh is None:
        raise SourceError(f"'{target}' is neither a folder nor a GitHub repo (owner/repo or URL).")
    return GitHubSource(*gh, token=token)
