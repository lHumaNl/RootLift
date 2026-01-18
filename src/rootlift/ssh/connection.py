"""SSH connection management."""

import io
import socket
import time
from pathlib import Path
from typing import Any, Callable, Dict, Optional, Tuple

import paramiko

from rootlift.exceptions import (
    AuthenticationError,
    AuthenticationFailedError,
    ConnectionError,
    ConnectionRefusedError,
    ConnectionTimeoutError,
    HostKeyMismatchError,
    HostKeyUnknownError,
    HostUnreachableError,
    KeyLoadError,
    KeyPassphraseError,
)
from rootlift.ssh.hostkeys import HostKeyPolicy, HostKeyVerifier
from rootlift.utils.helpers import expand_path


class SSHConnection:
    """Manages SSH connection to a remote host."""

    def __init__(
        self,
        host: str,
        port: int = 22,
        user: str = "",
        key_path: Optional[str] = None,
        key_content: Optional[str] = None,
        key_passphrase: Optional[str] = None,
        connect_timeout: int = 30,
        host_key_check: str = "strict",
        known_hosts_file: Optional[str] = None,
    ) -> None:
        """
        Initialize SSH connection parameters.

        Args:
            host: Remote hostname or IP
            port: SSH port
            user: SSH username
            key_path: Path to private key file
            key_content: Private key content (alternative to path)
            key_passphrase: Key passphrase if encrypted
            connect_timeout: Connection timeout in seconds
            host_key_check: Host key verification mode (strict/warn/disable)
            known_hosts_file: Path to known_hosts file
        """
        self.host = host
        self.port = port
        self.user = user or self._get_current_user()
        self.key_path = key_path
        self.key_content = key_content
        self.key_passphrase = key_passphrase
        self.connect_timeout = connect_timeout
        self.host_key_check = host_key_check
        self.known_hosts_file = known_hosts_file

        self._client: Optional[paramiko.SSHClient] = None
        self._transport: Optional[paramiko.Transport] = None
        self._connected = False

    @staticmethod
    def _get_current_user() -> str:
        """Get current system username."""
        import getpass
        return getpass.getuser()

    def connect(self) -> None:
        """
        Establish SSH connection.

        Raises:
            ConnectionError: If connection fails
            AuthenticationError: If authentication fails
        """
        if self._connected:
            return

        self._client = paramiko.SSHClient()

        # Configure host key policy
        policy = self._get_host_key_policy()
        self._client.set_missing_host_key_policy(policy)

        # Load known hosts
        if self.host_key_check != "disable":
            self._load_known_hosts()

        # Load private key
        pkey = self._load_private_key()

        try:
            self._client.connect(
                hostname=self.host,
                port=self.port,
                username=self.user,
                pkey=pkey,
                timeout=self.connect_timeout,
                allow_agent=True,
                look_for_keys=True if not pkey else False,
                banner_timeout=self.connect_timeout,
                auth_timeout=self.connect_timeout,
            )
            self._transport = self._client.get_transport()
            self._connected = True

        except paramiko.AuthenticationException as e:
            raise AuthenticationFailedError(
                f"SSH authentication failed for {self.user}@{self.host}:{self.port}",
                details={"user": self.user, "host": self.host, "error": str(e)},
            ) from e

        except paramiko.BadHostKeyException as e:
            raise HostKeyMismatchError(
                f"Host key verification failed for {self.host}. "
                "The host key has changed or doesn't match known_hosts.",
                details={"host": self.host, "error": str(e)},
            ) from e

        except socket.timeout:
            raise ConnectionTimeoutError(
                f"Connection to {self.host}:{self.port} timed out after {self.connect_timeout}s",
                details={"host": self.host, "port": self.port, "timeout": self.connect_timeout},
            )

        except socket.gaierror as e:
            raise HostUnreachableError(
                f"Cannot resolve hostname {self.host}: {e}",
                details={"host": self.host, "error": str(e)},
            ) from e

        except ConnectionRefusedError as e:
            raise ConnectionRefusedError(
                f"Connection to {self.host}:{self.port} refused",
                details={"host": self.host, "port": self.port, "error": str(e)},
            ) from e

        except OSError as e:
            if "Network is unreachable" in str(e):
                raise HostUnreachableError(
                    f"Network is unreachable for {self.host}",
                    details={"host": self.host, "error": str(e)},
                ) from e
            raise ConnectionError(
                f"Failed to connect to {self.host}:{self.port}: {e}",
                details={"host": self.host, "port": self.port, "error": str(e)},
            ) from e

        except Exception as e:
            raise ConnectionError(
                f"SSH connection error: {e}",
                details={"host": self.host, "port": self.port, "error": str(e)},
            ) from e

    def disconnect(self) -> None:
        """Close SSH connection."""
        if self._client:
            try:
                self._client.close()
            except Exception:
                pass
            self._client = None
            self._transport = None
            self._connected = False

    def is_connected(self) -> bool:
        """Check if connection is active."""
        if not self._connected or not self._transport:
            return False
        return self._transport.is_active()

    def exec_command(
        self,
        command: str,
        timeout: Optional[int] = None,
        get_pty: bool = False,
        stdin_data: Optional[str] = None,
    ) -> Tuple[int, str, str]:
        """
        Execute command on remote host.

        Args:
            command: Command to execute
            timeout: Command timeout in seconds
            get_pty: Whether to allocate pseudo-terminal
            stdin_data: Optional data to send to stdin (e.g., password for sudo -S)

        Returns:
            Tuple of (exit_code, stdout, stderr)

        Raises:
            ConnectionError: If not connected
        """
        if not self.is_connected():
            raise ConnectionError("Not connected to SSH server")

        try:
            stdin, stdout, stderr = self._client.exec_command(
                command,
                timeout=timeout,
                get_pty=get_pty,
            )

            # Send stdin data if provided (e.g., for sudo -S)
            if stdin_data:
                stdin.write(stdin_data)
                if not stdin_data.endswith("\n"):
                    stdin.write("\n")
                stdin.flush()
                stdin.channel.shutdown_write()

            exit_code = stdout.channel.recv_exit_status()
            stdout_data = stdout.read().decode("utf-8", errors="replace")
            stderr_data = stderr.read().decode("utf-8", errors="replace")

            return exit_code, stdout_data, stderr_data

        except socket.timeout:
            from rootlift.exceptions import CommandTimeoutError
            raise CommandTimeoutError(
                f"Command timed out after {timeout}s: {command[:100]}...",
                details={"command": command, "timeout": timeout},
            )

    def exec_command_stream(
        self,
        command: str,
        timeout: Optional[int] = None,
        chunk_callback: Optional[Callable[[bytes], None]] = None,
        stdin_data: Optional[str] = None,
    ) -> Tuple[int, bytes]:
        """
        Execute command and stream stdout.

        Args:
            command: Command to execute
            timeout: Command timeout in seconds
            chunk_callback: Callback for each chunk of stdout
            stdin_data: Optional data to send to stdin (e.g., password for sudo -S)

        Returns:
            Tuple of (exit_code, complete_stdout)
        """
        if not self.is_connected():
            raise ConnectionError("Not connected to SSH server")

        try:
            stdin, stdout, stderr = self._client.exec_command(command, timeout=timeout)

            # Send stdin data if provided (e.g., for sudo -S)
            if stdin_data:
                stdin.write(stdin_data)
                if not stdin_data.endswith("\n"):
                    stdin.write("\n")
                stdin.flush()
                stdin.channel.shutdown_write()

            # Read stdout in chunks
            output_chunks = []
            while True:
                chunk = stdout.channel.recv(65536)
                if not chunk:
                    break
                output_chunks.append(chunk)
                if chunk_callback:
                    chunk_callback(chunk)

            exit_code = stdout.channel.recv_exit_status()
            return exit_code, b"".join(output_chunks)

        except socket.timeout:
            from rootlift.exceptions import CommandTimeoutError
            raise CommandTimeoutError(
                f"Command timed out after {timeout}s: {command[:100]}...",
                details={"command": command, "timeout": timeout},
            )

    def _get_host_key_policy(self) -> paramiko.MissingHostKeyPolicy:
        """Get appropriate host key policy."""
        if self.host_key_check == "disable":
            return paramiko.AutoAddPolicy()
        elif self.host_key_check == "warn":
            return paramiko.WarningPolicy()
        else:  # strict
            return paramiko.RejectPolicy()

    def _load_known_hosts(self) -> None:
        """Load known_hosts file."""
        if not self._client:
            return

        try:
            if self.known_hosts_file:
                self._client.load_host_keys(expand_path(self.known_hosts_file))
            else:
                # Try default locations
                default_known_hosts = expand_path("~/.ssh/known_hosts")
                if default_known_hosts.exists():
                    self._client.load_host_keys(str(default_known_hosts))
        except Exception:
            # Ignore errors loading known_hosts
            pass

    def _load_private_key(self) -> Optional[paramiko.PKey]:
        """Load private key for authentication."""
        # Try key content first
        if self.key_content:
            return self._load_key_from_content(self.key_content)

        # Try key path
        if self.key_path:
            return self._load_key_from_file(self.key_path)

        # Try default key locations
        default_keys = [
            "~/.ssh/id_ed25519",
            "~/.ssh/id_rsa",
            "~/.ssh/id_ecdsa",
        ]
        for key_path in default_keys:
            try:
                return self._load_key_from_file(key_path)
            except KeyLoadError:
                continue

        # No key found, will rely on ssh-agent
        return None

    def _load_key_from_file(self, key_path: str) -> paramiko.PKey:
        """Load private key from file."""
        path = expand_path(key_path)
        if not path.exists():
            raise KeyLoadError(
                f"SSH key file not found: {path}",
                details={"key_path": str(path)},
            )

        try:
            # Try different key types (DSSKey removed in newer Paramiko versions)
            key_classes = [
                paramiko.Ed25519Key,
                paramiko.RSAKey,
                paramiko.ECDSAKey,
            ]
            # Add DSSKey if available (deprecated in newer versions)
            if hasattr(paramiko, 'DSSKey'):
                key_classes.append(paramiko.DSSKey)

            for key_class in key_classes:
                try:
                    return key_class.from_private_key_file(
                        str(path),
                        password=self.key_passphrase,
                    )
                except paramiko.PasswordRequiredException:
                    raise KeyPassphraseError(
                        f"SSH key {path} requires a passphrase",
                        details={"key_path": str(path)},
                    )
                except paramiko.SSHException:
                    continue

            raise KeyLoadError(
                f"Failed to load SSH key: {path}. Unknown key format.",
                details={"key_path": str(path)},
            )

        except KeyPassphraseError:
            raise
        except Exception as e:
            raise KeyLoadError(
                f"Failed to load SSH key: {path}: {e}",
                details={"key_path": str(path), "error": str(e)},
            ) from e

    def _load_key_from_content(self, content: str) -> paramiko.PKey:
        """Load private key from string content."""
        key_classes = [
            paramiko.Ed25519Key,
            paramiko.RSAKey,
            paramiko.ECDSAKey,
            paramiko.DSSKey,
        ]

        for key_class in key_classes:
            try:
                key_file = io.StringIO(content)
                return key_class.from_private_key(
                    key_file,
                    password=self.key_passphrase,
                )
            except paramiko.PasswordRequiredException:
                raise KeyPassphraseError(
                    "SSH key requires a passphrase",
                    details={},
                )
            except paramiko.SSHException:
                continue

        raise KeyLoadError(
            "Failed to load SSH key from content. Unknown key format.",
            details={},
        )

    def __enter__(self) -> "SSHConnection":
        """Context manager entry."""
        self.connect()
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Context manager exit."""
        self.disconnect()


class SSHConnectionPool:
    """Pool of SSH connections for parallel operations."""

    def __init__(self, max_connections: int = 10) -> None:
        """
        Initialize connection pool.

        Args:
            max_connections: Maximum number of concurrent connections
        """
        self.max_connections = max_connections
        self._connections: Dict[str, SSHConnection] = {}
        self._connection_count = 0

    def get_connection(
        self,
        host: str,
        port: int = 22,
        **kwargs: Any,
    ) -> SSHConnection:
        """
        Get or create connection to host.

        Args:
            host: Remote hostname
            port: SSH port
            **kwargs: Additional SSHConnection parameters

        Returns:
            SSHConnection instance
        """
        key = f"{host}:{port}"

        if key in self._connections:
            conn = self._connections[key]
            if conn.is_connected():
                return conn
            # Remove stale connection
            del self._connections[key]
            self._connection_count -= 1

        # Check pool limit
        if self._connection_count >= self.max_connections:
            # Remove oldest connection
            oldest_key = next(iter(self._connections))
            self._connections[oldest_key].disconnect()
            del self._connections[oldest_key]
            self._connection_count -= 1

        # Create new connection
        conn = SSHConnection(host=host, port=port, **kwargs)
        conn.connect()
        self._connections[key] = conn
        self._connection_count += 1

        return conn

    def close_all(self) -> None:
        """Close all connections in pool."""
        for conn in self._connections.values():
            try:
                conn.disconnect()
            except Exception:
                pass
        self._connections.clear()
        self._connection_count = 0

    def __enter__(self) -> "SSHConnectionPool":
        """Context manager entry."""
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Context manager exit."""
        self.close_all()
