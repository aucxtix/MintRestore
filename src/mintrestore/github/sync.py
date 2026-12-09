"""Incremental git sync, size checks, Git LFS support, and versioned tags."""

from pathlib import Path
import subprocess

from mintrestore.core.exceptions import GitHubSyncError
from mintrestore.security.sanitizer import audit_directory_for_secrets


class GitBackupSync:
    """Manages local git backup repository, size checks, tags, and GitHub sync."""

    def __init__(self, repo_dir: Path, max_file_mb: int = 50, use_lfs: bool = False) -> None:
        self.repo_dir = repo_dir
        self.max_file_mb = max_file_mb
        self.use_lfs = use_lfs

    def _git(self, args: list[str], check: bool = True) -> subprocess.CompletedProcess:
        res = subprocess.run(
            ["git", "-C", str(self.repo_dir), *args],
            capture_output=True,
            text=True,
            check=False,
        )
        if check and res.returncode != 0:
            raise GitHubSyncError(res.stderr.strip() or f"git {' '.join(args)} failed")
        return res

    def init_repo(self, remote_url: str = "") -> None:
        """Initialize the backup directory as a git repository."""
        self.repo_dir.mkdir(parents=True, exist_ok=True)
        if not (self.repo_dir / ".git").exists():
            subprocess.run(["git", "init", "-b", "main", str(self.repo_dir)], check=True, capture_output=True)
            self._git(["config", "user.name", "MintRestore"], check=False)
            self._git(["config", "user.email", "mintrestore@local"], check=False)

        if self.use_lfs:
            attrs = self.repo_dir / ".gitattributes"
            if not attrs.exists():
                attrs.write_text("*.png filter=lfs diff=lfs merge=lfs -text\n*.ttf filter=lfs diff=lfs merge=lfs -text\n", encoding="utf-8")

        if remote_url:
            remotes = self._git(["remote"], check=False).stdout.split()
            if "origin" in remotes:
                self._git(["remote", "set-url", "origin", remote_url])
            else:
                self._git(["remote", "add", "origin", remote_url])

    def check_large_files(self) -> list[str]:
        """Return any files exceeding max_file_mb before committing."""
        limit = self.max_file_mb * 1024 * 1024
        oversized: list[str] = []
        for path in self.repo_dir.rglob("*"):
            if ".git" in path.parts or not path.is_file() or path.is_symlink():
                continue
            if path.stat().st_size > limit:
                oversized.append(str(path.relative_to(self.repo_dir)))
        return oversized

    def commit_snapshot(self, version_tag: str, message: str = "") -> bool:
        """Stage changes, enforce size guard, commit, and tag version."""
        self.init_repo()
        oversized = self.check_large_files()
        if oversized:
            raise GitHubSyncError(f"Oversized files exceed {self.max_file_mb}MB limit: {oversized}")

        self._git(["add", "-A"])
        status = self._git(["status", "--porcelain"]).stdout.strip()
        if not status:
            return False
        self._git(["commit", "-m", message or f"backup: {version_tag}"])
        if version_tag:
            self._git(["tag", "-f", version_tag])
        return True

    def list_versions(self) -> list[str]:
        """List available backup version tags newest-first."""
        if not (self.repo_dir / ".git").exists():
            return []
        res = self._git(["tag", "--sort=-creatordate"], check=False)
        return [t.strip() for t in res.stdout.splitlines() if t.strip()]

    def push(self) -> None:
        """Audit staged repository for secrets, then push main branch and tags to origin."""
        findings = audit_directory_for_secrets(self.repo_dir)
        if findings:
            raise GitHubSyncError(f"Secret audit blocked push: {findings}")
        self._git(["push", "-u", "origin", "main", "--tags"])

    def clone_or_pull(self, remote_url: str, version_tag: str = "") -> None:
        """Download backup repository or pull updates and optionally checkout a tag."""
        if (self.repo_dir / ".git").exists():
            self._git(["fetch", "--all", "--tags"])
            self._git(["checkout", version_tag or "main"])
        else:
            self.repo_dir.parent.mkdir(parents=True, exist_ok=True)
            res = subprocess.run(
                ["git", "clone", remote_url, str(self.repo_dir)],
                capture_output=True,
                text=True,
                check=False,
            )
            if res.returncode != 0:
                raise GitHubSyncError(res.stderr.strip() or "Failed to clone backup repository")
            if version_tag:
                self._git(["checkout", version_tag])
