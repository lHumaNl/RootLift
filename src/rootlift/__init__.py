"""
RootLift - Cross-platform CLI tool for securely downloading root-owned files
from remote Linux servers via SSH.
"""

__version__ = "1.0.0"
__author__ = "RootLift Team"

from rootlift.exceptions import (
    RootLiftError,
    ConfigError,
    ConnectionError,
    AuthenticationError,
    PermissionError,
    TransferError,
    ChecksumError,
    TimeoutError,
)

__all__ = [
    "__version__",
    "RootLiftError",
    "ConfigError",
    "ConnectionError",
    "AuthenticationError",
    "PermissionError",
    "TransferError",
    "ChecksumError",
    "TimeoutError",
]
