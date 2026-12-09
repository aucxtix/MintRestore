"""Application paths, runtime settings, and user configuration."""

from dataclasses import asdict, dataclass, field
import json
from pathlib import Path


DEFAULT_EXCLUDE_PATTERNS = [
    "*.db*",
    "*cookies*",
    "*Cookies*",
    "*Login Data*",
    "*Web Data*",
    "*key4.db*",
    "*logins.json*",
    "*cert9.db*",
    "id_rsa*",
    "id_ed25519*",
    "id_ecdsa*",
    "*.pem",
    "*.key",
    "*.p12",
    "*.kdbx",
    "*token*",
    "*secret*",
    "*credentials*",
    "*.backup*",
    "*.before-fix*",
    "*.orig",
    "__pycache__",
    ".git",
    "Cache",
    "CachedData",
    "GPUCache",
    "Code Cache",
]


@dataclass
class AppPaths:
    """Standard XDG-compliant directories for MintRestore."""

    home: Path = field(default_factory=Path.home)

    @property
    def config_dir(self) -> Path:
        return self.home / ".config" / "mintrestore"

    @property
    def data_dir(self) -> Path:
        return self.home / ".local" / "share" / "mintrestore"

    @property
    def state_dir(self) -> Path:
        return self.home / ".local" / "state" / "mintrestore"

    @property
    def default_backup_dir(self) -> Path:
        return self.data_dir / "backup-repo"

    @property
    def rollback_dir(self) -> Path:
        return self.data_dir / "rollbacks"

    @property
    def db_path(self) -> Path:
        return self.data_dir / "mintrestore.db"

    @property
    def log_file(self) -> Path:
        return self.state_dir / "mintrestore.log"

    @property
    def settings_file(self) -> Path:
        return self.config_dir / "settings.json"

    def ensure_dirs(self) -> None:
        """Create required application directories."""
        for p in (self.config_dir, self.data_dir, self.state_dir, self.rollback_dir):
            p.mkdir(parents=True, exist_ok=True)


@dataclass
class UserSettings:
    """Persistent user preferences for MintRestore."""

    backup_dir: str = ""
    github_repo: str = ""
    github_private: bool = True
    auto_backup: bool = False
    retention_count: int = 5
    max_file_size_mb: int = 50
    enable_git_lfs: bool = False
    dry_run_default: bool = False
    create_pre_restore_snapshot: bool = True
    exclude_patterns: list[str] = field(default_factory=lambda: list(DEFAULT_EXCLUDE_PATTERNS))

    @classmethod
    def load(cls, paths: AppPaths) -> "UserSettings":
        """Load settings from disk or return defaults."""
        if not paths.settings_file.exists():
            instance = cls(backup_dir=str(paths.default_backup_dir))
            return instance
        data = json.loads(paths.settings_file.read_text(encoding="utf-8"))
        defaults = asdict(cls(backup_dir=str(paths.default_backup_dir)))
        defaults.update(data)
        if not defaults["backup_dir"]:
            defaults["backup_dir"] = str(paths.default_backup_dir)
        return cls(**defaults)

    def save(self, paths: AppPaths) -> None:
        """Persist settings safely to disk."""
        paths.ensure_dirs()
        paths.settings_file.write_text(
            json.dumps(asdict(self), indent=2) + "\n", encoding="utf-8"
        )
