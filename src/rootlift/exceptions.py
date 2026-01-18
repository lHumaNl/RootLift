"""
RootLift exception hierarchy.

Exit codes:
- 0: Success
- 1: General error
- 2: Connection failed
- 3: Authentication failed
- 4: Permission denied (sudo)
- 5: Remote file not found
- 6: Checksum mismatch
- 7: Timeout exceeded
- 8: Partial failure (batch mode)
- 10: Lock conflict
- 130: Interrupted (Ctrl+C)
"""

from typing import Optional


class RootLiftError(Exception):
    """Base exception for all RootLift errors."""

    exit_code: int = 1
    retryable: bool = False

    def __init__(self, message: str, details: Optional[dict] = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}

    def __str__(self) -> str:
        return self.message


# Configuration Errors (non-retryable)
class ConfigError(RootLiftError):
    """Configuration file or validation error."""

    exit_code = 1
    retryable = False


class ConfigSyntaxError(ConfigError):
    """YAML syntax error in configuration file."""

    pass


class ConfigValidationError(ConfigError):
    """Schema validation failed."""

    pass


class ConfigNotFoundError(ConfigError):
    """Configuration file not found."""

    pass


# Connection Errors (retryable)
class ConnectionError(RootLiftError):
    """SSH connection error."""

    exit_code = 2
    retryable = True


class ConnectionRefusedError(ConnectionError):
    """Connection refused by remote host."""

    pass


class ConnectionTimeoutError(ConnectionError):
    """Connection timed out."""

    pass


class HostUnreachableError(ConnectionError):
    """Host is unreachable (no route)."""

    pass


# Authentication Errors (non-retryable)
class AuthenticationError(RootLiftError):
    """SSH authentication error."""

    exit_code = 3
    retryable = False


class AuthenticationFailedError(AuthenticationError):
    """SSH authentication failed (invalid credentials)."""

    pass


class HostKeyMismatchError(AuthenticationError):
    """Host key verification failed (possible MITM)."""

    pass


class HostKeyUnknownError(AuthenticationError):
    """Host key unknown (strict mode)."""

    pass


class KeyLoadError(AuthenticationError):
    """Failed to load SSH private key."""

    pass


class KeyPassphraseError(AuthenticationError):
    """SSH key passphrase required or incorrect."""

    pass


# Permission Errors (non-retryable)
class PermissionError(RootLiftError):
    """Permission or sudo error."""

    exit_code = 4
    retryable = False


class SudoPasswordRequiredError(PermissionError):
    """NOPASSWD not configured for sudo."""

    pass


class SudoNotAllowedError(PermissionError):
    """Command not allowed in sudoers."""

    pass


class FilePermissionDeniedError(PermissionError):
    """Cannot read remote file (permission denied)."""

    pass


# Resource Errors
class ResourceError(RootLiftError):
    """Resource-related error."""

    exit_code = 5
    retryable = False


class FileNotFoundError(ResourceError):
    """Remote file or directory not found."""

    pass


class DiskFullError(ResourceError):
    """No space left on local disk."""

    pass


class MemoryError(ResourceError):
    """Out of memory."""

    retryable = False


class DiskSpaceError(ResourceError):
    """Insufficient disk space for transfer."""

    pass


# Transfer Errors (retryable)
class TransferError(RootLiftError):
    """File transfer error."""

    exit_code = 6
    retryable = True


class TransferInterruptedError(TransferError):
    """Transfer was interrupted."""

    pass


class ChecksumError(TransferError):
    """Checksum verification failed."""

    exit_code = 6
    retryable = True


class ChecksumMismatchError(ChecksumError):
    """Remote and local checksums do not match."""

    pass


# Timeout Errors (retryable)
class TimeoutError(RootLiftError):
    """Operation timed out."""

    exit_code = 7
    retryable = True


class CommandTimeoutError(TimeoutError):
    """Remote command execution timed out."""

    pass


class TransferTimeoutError(TimeoutError):
    """File transfer timed out."""

    pass


# Backend Errors
class BackendError(RootLiftError):
    """Backend-related error."""

    exit_code = 1
    retryable = False


class BackendUnavailableError(BackendError):
    """Requested backend is not available."""

    pass


class RsyncNotFoundError(BackendError):
    """rsync binary not found on system."""

    pass


# Credential Errors
class CredentialError(RootLiftError):
    """Credential resolution error."""

    exit_code = 3
    retryable = False


class CredentialNotFoundError(CredentialError):
    """Named credential not found."""

    pass


class CredentialResolutionError(CredentialError):
    """Failed to resolve credential from source."""

    pass


# Batch/Job Errors
class PartialFailureError(RootLiftError):
    """Some jobs in batch failed."""

    exit_code = 8
    retryable = False

    def __init__(
        self,
        message: str,
        successful: int = 0,
        failed: int = 0,
        details: Optional[dict] = None,
    ) -> None:
        super().__init__(message, details)
        self.successful = successful
        self.failed = failed


# Lock Errors
class LockError(RootLiftError):
    """File locking error."""

    exit_code = 10
    retryable = False


class LockConflictError(LockError):
    """Another process holds the lock."""

    pass


class StaleLockError(LockError):
    """Lock file is stale (owner process not running)."""

    pass


# Interrupt
class InterruptedError(RootLiftError):
    """Operation was interrupted by user (Ctrl+C)."""

    exit_code = 130
    retryable = False


# Mapping of error types to exit codes for convenience
EXIT_CODES = {
    "success": 0,
    "general": 1,
    "connection": 2,
    "authentication": 3,
    "permission": 4,
    "not_found": 5,
    "checksum": 6,
    "timeout": 7,
    "partial": 8,
    "lock": 10,
    "interrupted": 130,
}


def is_retryable(error: Exception) -> bool:
    """Check if an error is retryable."""
    if isinstance(error, RootLiftError):
        return error.retryable
    # Network errors from paramiko are generally retryable
    error_name = type(error).__name__.lower()
    retryable_patterns = ["timeout", "connection", "socket", "eof"]
    return any(pattern in error_name for pattern in retryable_patterns)
