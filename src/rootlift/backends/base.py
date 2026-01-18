"""Base backend interface."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from rootlift.config.models import SudoMode


@dataclass
class TransferResult:
    """Result of a file transfer operation."""

    success: bool
    remote_path: str
    local_path: str
    bytes_transferred: int = 0
    duration_seconds: float = 0.0
    checksum: Optional[str] = None
    error: Optional[str] = None
    retries: int = 0
    backend: str = ""
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def transfer_speed(self) -> float:
        """Get transfer speed in bytes per second."""
        if self.duration_seconds > 0:
            return self.bytes_transferred / self.duration_seconds
        return 0.0

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "success": self.success,
            "remote_path": self.remote_path,
            "local_path": self.local_path,
            "bytes_transferred": self.bytes_transferred,
            "duration_seconds": self.duration_seconds,
            "transfer_speed_bps": self.transfer_speed,
            "checksum": self.checksum,
            "error": self.error,
            "retries": self.retries,
            "backend": self.backend,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "metadata": self.metadata,
        }


# Progress callback type
ProgressCallback = Callable[[int, int, float], None]


class BaseBackend(ABC):
    """Abstract base class for transfer backends."""

    name: str = "base"

    def __init__(
        self,
        host: str,
        port: int = 22,
        user: str = "",
        key_path: Optional[str] = None,
        key_content: Optional[str] = None,
        key_passphrase: Optional[str] = None,
        connect_timeout: int = 30,
        transfer_timeout: int = 300,
        bandwidth_limit: int = 0,
        host_key_check: str = "strict",
        sudo: Optional["SudoMode"] = None,
        sudo_password: Optional[str] = None,
    ) -> None:
        """
        Initialize backend.

        Args:
            host: Remote hostname
            port: SSH port
            user: SSH username
            key_path: Path to private key
            key_content: Private key content
            key_passphrase: Key passphrase
            connect_timeout: Connection timeout
            transfer_timeout: Transfer timeout
            bandwidth_limit: Bandwidth limit in KB/s (0 = unlimited)
            host_key_check: Host key verification mode
            sudo: Sudo mode (false/true/auto)
            sudo_password: Password for sudo commands (if required)
        """
        self.host = host
        self.port = port
        self.user = user
        self.key_path = key_path
        self.key_content = key_content
        self.key_passphrase = key_passphrase
        self.connect_timeout = connect_timeout
        self.transfer_timeout = transfer_timeout
        self.bandwidth_limit = bandwidth_limit
        self.host_key_check = host_key_check
        self.sudo = sudo
        self.sudo_password = sudo_password

    @abstractmethod
    def connect(self) -> None:
        """Establish connection to remote host."""
        pass

    @abstractmethod
    def disconnect(self) -> None:
        """Close connection."""
        pass

    @abstractmethod
    def is_connected(self) -> bool:
        """Check if connected."""
        pass

    @abstractmethod
    def fetch_file(
        self,
        remote_path: str,
        local_path: str,
        progress_callback: Optional[ProgressCallback] = None,
    ) -> TransferResult:
        """
        Download a single file.

        Args:
            remote_path: Path to remote file
            local_path: Path to save locally
            progress_callback: Optional callback for progress updates

        Returns:
            TransferResult with operation details
        """
        pass

    @abstractmethod
    def fetch_directory(
        self,
        remote_path: str,
        local_path: str,
        exclude: Optional[List[str]] = None,
        progress_callback: Optional[ProgressCallback] = None,
    ) -> TransferResult:
        """
        Download a directory.

        Args:
            remote_path: Path to remote directory
            local_path: Path to save locally
            exclude: Patterns to exclude
            progress_callback: Optional callback for progress updates

        Returns:
            TransferResult with operation details
        """
        pass

    @abstractmethod
    def get_remote_checksum(
        self,
        remote_path: str,
        algorithm: str = "sha256",
    ) -> Optional[str]:
        """
        Get checksum of remote file.

        Args:
            remote_path: Path to remote file
            algorithm: Hash algorithm (md5, sha256, sha512)

        Returns:
            Checksum string or None if failed
        """
        pass

    @abstractmethod
    def get_remote_size(self, remote_path: str) -> Optional[int]:
        """
        Get size of remote file/directory.

        Args:
            remote_path: Path to remote file/directory

        Returns:
            Size in bytes or None if failed
        """
        pass

    @abstractmethod
    def path_exists(self, remote_path: str) -> bool:
        """
        Check if remote path exists.

        Args:
            remote_path: Path to check

        Returns:
            True if exists
        """
        pass

    @abstractmethod
    def is_directory(self, remote_path: str) -> bool:
        """
        Check if remote path is a directory.

        Args:
            remote_path: Path to check

        Returns:
            True if directory
        """
        pass

    @abstractmethod
    def list_directory(
        self,
        remote_path: str,
        pattern: str = "*",
    ) -> List[Dict[str, Any]]:
        """
        List directory contents.

        Args:
            remote_path: Directory path
            pattern: Glob pattern for filtering

        Returns:
            List of file info dictionaries
        """
        pass

    def __enter__(self) -> "BaseBackend":
        """Context manager entry."""
        self.connect()
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Context manager exit."""
        self.disconnect()
