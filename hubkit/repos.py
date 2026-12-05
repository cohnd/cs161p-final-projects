"""Repository URLs and the git operations the hub needs."""
from __future__ import annotations

import configparser
import os
import re
import subprocess
from dataclasses import dataclass


@dataclass(frozen=True)
class RepoRef:
    """A hosted git repository, e.g. github.com/owner/name."""

    host: str
    owner: str
    name: str

    @property
    def web_url(self) -> str:
        return "https://%s/%s/%s" % (self.host, self.owner, self.name)

    @property
    def clone_url(self) -> str:
        return self.web_url + ".git"

    @property
    def key(self) -> str:
        """Case-insensitive identity, for matching the same repo written differently."""
        return ("%s/%s/%s" % (self.host, self.owner, self.name)).lower()

    @property
    def folder_name(self) -> str:
        """Folder under projects/: '<owner>-<repo>' keeps same-named repos apart."""
        return re.sub(r"[^A-Za-z0-9._-]+", "-", "%s-%s" % (self.owner, self.name)).strip("-.")


_URL_PATTERNS = (
    re.compile(r"^(?:https?://)?(?:www\.)?(?P<host>github\.com|gitlab\.com|bitbucket\.org)/(?P<owner>[^/\s]+)/(?P<name>[^/\s#?]+)"),
    re.compile(r"^git@(?P<host>[^:\s]+):(?P<owner>[^/\s]+)/(?P<name>[^/\s]+)$"),
    re.compile(r"^(?P<owner>[A-Za-z0-9-]+)/(?P<name>[A-Za-z0-9._-]+)$"),   # owner/repo shorthand
)


def parse_repo_url(text: str) -> RepoRef | None:
    """Accepts https URLs (with or without .git), git@ URLs and owner/repo."""
    text = (text or "").strip()
    for pattern in _URL_PATTERNS:
        m = pattern.match(text)
        if m:
            host = (m.groupdict().get("host") or "github.com").lower()
            name = re.sub(r"\.git$", "", m.group("name"))
            return RepoRef(host, m.group("owner"), name)
    return None


def origin_url(project_dir: str) -> str | None:
    """The clone's origin as a browsable https URL, with any credentials removed."""
    cfg_path = os.path.join(project_dir, ".git", "config")
    if not os.path.isfile(cfg_path):
        return None
    cfg = configparser.ConfigParser(strict=False, interpolation=None)
    try:
        cfg.read(cfg_path, encoding="utf-8")
        url = cfg.get('remote "origin"', "url")
    except (configparser.Error, OSError):
        return None
    url = re.sub(r"^(https?://)[^/@]+@", r"\1", url)          # strip user:token@
    ref = parse_repo_url(url)
    return ref.web_url if ref else None


def last_commit_date(project_dir: str) -> str | None:
    """ISO date of the checked-out commit, or None if unavailable."""
    if not os.path.isdir(os.path.join(project_dir, ".git")):
        return None
    try:
        result = subprocess.run(
            ["git", "-C", project_dir, "log", "-1", "--format=%cI"],
            capture_output=True, text=True, timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return result.stdout.strip() or None


def _git(*args: str, cwd: str | None = None) -> bool:
    print("  $ git " + " ".join(args), flush=True)
    return subprocess.run(["git", *args], cwd=cwd).returncode == 0


def clone(ref: RepoRef, dest: str) -> bool:
    return _git("clone", "--depth", "1", ref.clone_url, dest)


def pull(dest: str) -> bool:
    return _git("pull", "--ff-only", cwd=dest)
