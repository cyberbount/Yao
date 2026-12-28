"""Custom exceptions for Yao core, YAF format verification, and rollback handling."""

from __future__ import annotations

from pathlib import Path


class YaoError(Exception):
    """Base exception for expected application errors."""


class InvalidArchiveError(YaoError):
    """The archive is malformed, corrupt, or uses an unsupported version."""


class MetadataMismatchError(InvalidArchiveError):
    """External folder metadata conflicts with verified archive contents."""


class LegacyKdfLimitError(InvalidArchiveError):
    """A valid legacy YAO1 archive requests Argon2id cost above modern safe limits."""


class AuthenticationError(YaoError):
    """The password is wrong or authenticated archive data was modified."""


class UnsafePathError(YaoError):
    """An archive path would escape or violate safety rules at destination."""


class DependencyError(YaoError):
    """A required cryptographic dependency is not installed."""


class TaskCancelledError(YaoError):
    """The user requested a cooperative stop."""


class RestoreCommitError(YaoError):
    """A filesystem error interrupted commit after archive verification succeeded."""

    def __init__(
        self,
        message: str,
        *,
        rollback_succeeded: bool,
        rollback_dir: Path | None = None,
        failed_paths: list[str] | None = None,
        preserved_paths: list[str] | None = None,
    ) -> None:
        super().__init__(message)
        self.rollback_succeeded = rollback_succeeded
        self.rollback_dir = rollback_dir
        self.failed_paths = list(failed_paths or [])
        self.preserved_paths = list(preserved_paths or [])


class RollbackFailedError(RestoreCommitError):
    """Commit failed and best-effort rollback could not restore every prior item."""


class AuthError(YaoError, ValueError):
    """Authentication, account policy, rate limit, or OIDC verification error."""


class AccountRateLimitError(AuthError):
    """Too many failed authentication attempts within the lockout window."""


class PasswordPolicyError(AuthError):
    """Account or backup password does not satisfy policy requirements."""


class OidcVerificationError(AuthError):
    """OAuth/OIDC callback, state, redirect URI, JWS signature, or claim error."""
