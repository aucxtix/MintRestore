"""Versioned backup manifest schema and JSON serialization."""

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import json
from pathlib import Path

from mintrestore import __schema_version__, __version__


@dataclass
class BackupAsset:
    """Metadata describing a single backed-up file or directory asset."""

    category: str
    adapter: str
    relative_path: str
    target_path: str
    sha256: str
    size_bytes: int
    mode: int = 0o644
    is_symlink: bool = False
    symlink_target: str = ""


@dataclass
class BackupManifest:
    """Complete structured manifest for a MintRestore snapshot."""

    schema_version: str = __schema_version__
    app_version: str = __version__
    version_tag: str = ""
    created_at: str = ""
    system_info: dict = field(default_factory=dict)
    desktop_info: dict = field(default_factory=dict)
    categories: list[str] = field(default_factory=list)
    assets: list[BackupAsset] = field(default_factory=list)
    packages: dict = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    skipped: list[dict] = field(default_factory=list)
    incremental_reused: int = 0

    def __post_init__(self) -> None:
        if not self.created_at:
            self.created_at = datetime.now(timezone.utc).isoformat()
        if not self.version_tag:
            self.version_tag = datetime.now(timezone.utc).strftime("v%Y%m%d-%H%M%S")

    @property
    def total_bytes(self) -> int:
        return sum(a.size_bytes for a in self.assets)

    def to_dict(self) -> dict:
        return {
            "schema_version": self.schema_version,
            "app_version": self.app_version,
            "version_tag": self.version_tag,
            "created_at": self.created_at,
            "system_info": self.system_info,
            "desktop_info": self.desktop_info,
            "categories": self.categories,
            "assets": [asdict(a) for a in self.assets],
            "packages": self.packages,
            "warnings": self.warnings,
            "skipped": self.skipped,
            "incremental_reused": self.incremental_reused,
        }

    def save(self, path: Path) -> None:
        """Write manifest JSON atomically to disk."""
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.to_dict(), indent=2) + "\n", encoding="utf-8")
        tmp.replace(path)

    @classmethod
    def load(cls, path: Path) -> "BackupManifest":
        """Load manifest JSON from disk."""
        data = json.loads(path.read_text(encoding="utf-8"))
        assets = [BackupAsset(**a) for a in data.get("assets", [])]
        return cls(
            schema_version=data.get("schema_version", "1.0"),
            app_version=data.get("app_version", "1.0.0"),
            version_tag=data.get("version_tag", ""),
            created_at=data.get("created_at", ""),
            system_info=data.get("system_info", {}),
            desktop_info=data.get("desktop_info", {}),
            categories=data.get("categories", []),
            assets=assets,
            packages=data.get("packages", {}),
            warnings=data.get("warnings", []),
            skipped=data.get("skipped", []),
            incremental_reused=data.get("incremental_reused", 0),
        )
