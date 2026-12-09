"""GitHub CLI authentication checker and private repository validator."""

from dataclasses import dataclass
import json
import shutil
import subprocess

from mintrestore.core.exceptions import GitHubSyncError


@dataclass
class GitHubAuthStatus:
    """Authentication and account state from gh CLI."""

    gh_installed: bool
    authenticated: bool
    username: str = ""
    details: str = ""


def check_gh_auth() -> GitHubAuthStatus:
    """Verify gh CLI installation and active authentication without exposing tokens."""
    if not shutil.which("gh"):
        return GitHubAuthStatus(
            gh_installed=False,
            authenticated=False,
            details="GitHub CLI (gh) is not installed.",
        )
    res = subprocess.run(["gh", "auth", "status"], capture_output=True, text=True, check=False)
    combined = (res.stdout + "\n" + res.stderr).strip()
    if res.returncode != 0:
        return GitHubAuthStatus(gh_installed=True, authenticated=False, details=combined)

    user = ""
    for line in combined.splitlines():
        if "Logged in to github.com account" in line:
            parts = line.split("account", 1)[1].strip().split()
            if parts:
                user = parts[0]
                break
    return GitHubAuthStatus(gh_installed=True, authenticated=True, username=user, details="Authenticated via gh")


def validate_repository(repo_slug: str, require_private: bool = True) -> dict:
    """Inspect a GitHub repository via gh API and verify privacy policy."""
    if "/" not in repo_slug:
        raise GitHubSyncError(f"Repository must be in 'owner/name' format: {repo_slug}")
    res = subprocess.run(
        ["gh", "repo", "view", repo_slug, "--json", "nameWithOwner,isPrivate,url"],
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode != 0:
        raise GitHubSyncError(res.stderr.strip() or f"Cannot access repository {repo_slug}")
    info = json.loads(res.stdout)
    if require_private and not info.get("isPrivate", False):
        raise GitHubSyncError(
            f"Repository {repo_slug} is public; MintRestore requires a private backup repository by default."
        )
    return info


def ensure_private_repo(repo_slug: str) -> str:
    """Return clone URL for an existing private repo, or create one via gh CLI."""
    try:
        info = validate_repository(repo_slug, require_private=True)
        return info["url"]
    except GitHubSyncError:
        res = subprocess.run(
            ["gh", "repo", "create", repo_slug, "--private"],
            capture_output=True,
            text=True,
            check=False,
        )
        if res.returncode != 0:
            raise GitHubSyncError(res.stderr.strip() or f"Could not create private repo {repo_slug}")
        return f"https://github.com/{repo_slug}.git"

