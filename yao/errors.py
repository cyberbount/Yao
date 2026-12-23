class YaoError(Exception):
    """Base exception for expected application errors."""


class InvalidArchiveError(YaoError):
    """The archive is malformed, corrupt, or uses an unsupported version."""


class AuthenticationError(YaoError):
    """The password is wrong or authenticated archive data was modified."""


class UnsafePathError(YaoError):
    """An archive path would escape the selected restore destination."""


class DependencyError(YaoError):
    """A required cryptographic dependency is not installed."""


class TaskCancelledError(YaoError):
    """The user requested a cooperative stop."""
