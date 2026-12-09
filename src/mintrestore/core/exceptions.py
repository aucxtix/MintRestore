"""Custom exception hierarchy for MintRestore."""


class MintRestoreError(Exception):
    """Base exception for all MintRestore errors."""


class SecurityValidationError(MintRestoreError):
    """Raised when path validation or secret-filtering detects a violation."""


class DetectionError(MintRestoreError):
    """Raised when system or desktop environment detection fails."""


class BackupError(MintRestoreError):
    """Raised during backup collection or serialization."""


class RestoreError(MintRestoreError):
    """Raised during restore planning, application, or rollback."""


class CompatibilityError(MintRestoreError):
    """Raised when a target system is incompatible with a backup component."""


class GitHubSyncError(MintRestoreError):
    """Raised when GitHub CLI authentication or synchronization fails."""
