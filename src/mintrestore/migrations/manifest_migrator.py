"""Versioned backup manifest schema migration pipeline."""

from copy import deepcopy

from mintrestore import __schema_version__


def migrate_manifest_dict(raw: dict) -> tuple[dict, list[str]]:
    """Upgrade an older manifest dictionary to the current schema safely."""
    data = deepcopy(raw)
    notes: list[str] = []
    ver = str(data.get("schema_version", "0.9"))

    if ver == "0.9":
        # 0.9 -> 1.0 added incremental_reused, skipped, and normalized adapter keys
        data.setdefault("incremental_reused", 0)
        data.setdefault("skipped", [])
        data.setdefault("warnings", [])
        data.setdefault("packages", {})
        for asset in data.get("assets", []):
            asset.setdefault("is_symlink", False)
            asset.setdefault("symlink_target", "")
        data["schema_version"] = "1.0"
        notes.append("Migrated manifest schema 0.9 -> 1.0 (preserved all assets and metadata).")
        ver = "1.0"

    if ver != __schema_version__:
        notes.append(
            f"Unknown schema version '{ver}'; preserved unknown fields for backward compatibility."
        )
    return data, notes
