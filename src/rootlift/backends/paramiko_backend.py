"""Paramiko-based SSH backend for file transfers."""

import os
import tarfile
import tempfile
import time
from datetime import datetime
from io import BytesIO
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from rootlift.backends.base import BaseBackend, ProgressCallback, TransferResult
from rootlift.config.models import SudoMode
from rootlift.exceptions import (
    FileNotFoundError,
    FilePermissionDeniedError,
    SudoNotAllowedError,
    SudoPasswordRequiredError,
    TransferError,
    TransferInterruptedError,
)
from rootlift.ssh.connection import SSHConnection
from rootlift.utils.helpers import ensure_dir, normalize_remote_path


class ParamikoBackend(BaseBackend):
    """Transfer backend using Paramiko (SSH + tar streaming)."""

    name = "paramiko"

    def __init__(self, **kwargs: Any) -> None:
        """Initialize Paramiko backend."""
        super().__init__(**kwargs)
        self._ssh: Optional[SSHConnection] = None

    def _get_sudo_attempts(self) -> List[bool]:
        """Get list of sudo attempts based on sudo setting.

        Returns list of booleans indicating whether to use sudo for each attempt.
        - sudo=false: [False] - only try without sudo
        - sudo=true: [True] - only try with sudo
        - sudo=auto: [False, True] - try without sudo first, then with sudo
        """
        if self.sudo == SudoMode.ON:
            return [True]
        elif self.sudo == SudoMode.OFF:
            return [False]
        else:  # AUTO or None (default to auto)
            return [False, True]

    def _build_sudo_command(self, command: str, use_sudo: bool) -> str:
        """Build command with sudo prefix if needed.

        Args:
            command: The base command to execute
            use_sudo: Whether to use sudo

        Returns:
            Command string with sudo prefix if use_sudo is True.
            Uses sudo -S when sudo_password is available.
        """
        if not use_sudo:
            return command

        # Use sudo -S (read password from stdin) if password is available
        if self.sudo_password:
            return f"sudo -S {command}"
        else:
            return f"sudo {command}"

    def _get_sudo_stdin(self, use_sudo: bool) -> Optional[str]:
        """Get stdin data for sudo command (password if needed).

        Args:
            use_sudo: Whether sudo is being used

        Returns:
            Password string if use_sudo and sudo_password set, else None
        """
        if use_sudo and self.sudo_password:
            return self.sudo_password
        return None

    def connect(self) -> None:
        """Establish SSH connection."""
        if self._ssh and self._ssh.is_connected():
            return

        self._ssh = SSHConnection(
            host=self.host,
            port=self.port,
            user=self.user,
            key_path=self.key_path,
            key_content=self.key_content,
            key_passphrase=self.key_passphrase,
            connect_timeout=self.connect_timeout,
            host_key_check=self.host_key_check,
        )
        self._ssh.connect()

    def disconnect(self) -> None:
        """Close SSH connection."""
        if self._ssh:
            self._ssh.disconnect()
            self._ssh = None

    def is_connected(self) -> bool:
        """Check if connected."""
        return self._ssh is not None and self._ssh.is_connected()

    def fetch_file(
        self,
        remote_path: str,
        local_path: str,
        progress_callback: Optional[ProgressCallback] = None,
    ) -> TransferResult:
        """Download a single file using cat (with sudo fallback)."""
        started_at = datetime.now()
        remote_path = normalize_remote_path(remote_path)
        local_path_obj = Path(local_path)

        # Ensure local directory exists
        ensure_dir(local_path_obj.parent)

        # Get file size first for progress reporting
        remote_size = self.get_remote_size(remote_path)
        escaped_path = self._escape_path(remote_path)

        # Try based on sudo setting
        last_error = None
        for use_sudo in self._get_sudo_attempts():
            command = self._build_sudo_command(f"cat {escaped_path}", use_sudo)
            stdin_data = self._get_sudo_stdin(use_sudo)

            bytes_received = 0
            chunks: List[bytes] = []

            def chunk_callback(chunk: bytes) -> None:
                nonlocal bytes_received
                chunks.append(chunk)
                bytes_received += len(chunk)
                if progress_callback and remote_size:
                    progress_callback(bytes_received, remote_size, 0.0)

            try:
                exit_code, _ = self._ssh.exec_command_stream(
                    command,
                    timeout=self.transfer_timeout,
                    chunk_callback=chunk_callback,
                    stdin_data=stdin_data,
                )

                # Check for errors
                if exit_code != 0:
                    last_error = f"cat exited with code {exit_code}"
                    continue  # Try with sudo

                # Success - write to local file
                content = b"".join(chunks)
                with open(local_path_obj, "wb") as f:
                    f.write(content)

                completed_at = datetime.now()
                duration = (completed_at - started_at).total_seconds()

                return TransferResult(
                    success=True,
                    remote_path=remote_path,
                    local_path=str(local_path_obj),
                    bytes_transferred=len(content),
                    duration_seconds=duration,
                    backend=self.name,
                    started_at=started_at,
                    completed_at=completed_at,
                )

            except Exception as e:
                last_error = str(e)
                continue

        # All attempts failed
        raise TransferError(
            f"Failed to read remote file: {last_error}",
            details={"remote_path": remote_path},
        )

    def fetch_directory(
        self,
        remote_path: str,
        local_path: str,
        exclude: Optional[List[str]] = None,
        progress_callback: Optional[ProgressCallback] = None,
    ) -> TransferResult:
        """Download directory using tar (with sudo fallback)."""
        started_at = datetime.now()
        remote_path = normalize_remote_path(remote_path)
        local_path_obj = Path(local_path)

        # Ensure local directory exists
        ensure_dir(local_path_obj)

        # Build tar command with exclusions
        exclude_args = ""
        if exclude:
            exclude_args = " ".join(
                f"--exclude={self._escape_pattern(p)}" for p in exclude
            )

        # Try based on sudo setting
        last_error = None
        for use_sudo in self._get_sudo_attempts():
            base_command = f"tar -czf - {exclude_args} -C / {remote_path.lstrip('/')}"
            command = self._build_sudo_command(base_command, use_sudo)
            stdin_data = self._get_sudo_stdin(use_sudo)

            # Stream tar archive
            bytes_received = 0
            chunks: List[bytes] = []

            def chunk_callback(chunk: bytes) -> None:
                nonlocal bytes_received
                chunks.append(chunk)
                bytes_received += len(chunk)
                if progress_callback:
                    progress_callback(bytes_received, 0, 0.0)

            try:
                exit_code, _ = self._ssh.exec_command_stream(
                    command,
                    timeout=self.transfer_timeout,
                    chunk_callback=chunk_callback,
                    stdin_data=stdin_data,
                )

                if exit_code != 0:
                    last_error = f"tar exited with code {exit_code}"
                    continue  # Try with sudo

                # Check if we got valid data
                if not chunks:
                    last_error = "No data received from tar"
                    continue

                # Extract tar archive
                tar_data = b"".join(chunks)
                tar_buffer = BytesIO(tar_data)

                with tarfile.open(fileobj=tar_buffer, mode="r:gz") as tar:
                    # Extract with path adjustment
                    for member in tar.getmembers():
                        # Adjust path to extract to local_path
                        member.name = self._adjust_tar_member_path(member.name, remote_path)
                        tar.extract(member, local_path_obj)

                completed_at = datetime.now()
                duration = (completed_at - started_at).total_seconds()

                return TransferResult(
                    success=True,
                    remote_path=remote_path,
                    local_path=str(local_path_obj),
                    bytes_transferred=len(tar_data),
                    duration_seconds=duration,
                    backend=self.name,
                    started_at=started_at,
                    completed_at=completed_at,
                )

            except Exception as e:
                last_error = str(e)
                continue

        # All attempts failed
        completed_at = datetime.now()
        duration = (completed_at - started_at).total_seconds()

        # Try to get more specific error
        try:
            error_msg = self._get_sudo_error(remote_path)
        except Exception:
            error_msg = last_error or "Unknown error"

        return TransferResult(
            success=False,
            remote_path=remote_path,
            local_path=str(local_path_obj),
            error=error_msg,
            duration_seconds=duration,
            backend=self.name,
            started_at=started_at,
            completed_at=completed_at,
        )

    def get_remote_checksum(
        self,
        remote_path: str,
        algorithm: str = "sha256",
    ) -> Optional[str]:
        """Get checksum of remote file."""
        remote_path = normalize_remote_path(remote_path)

        checksum_cmd = {
            "md5": "md5sum",
            "sha256": "sha256sum",
            "sha512": "sha512sum",
        }.get(algorithm, "sha256sum")

        # Try based on sudo setting
        for use_sudo in self._get_sudo_attempts():
            base_command = f"{checksum_cmd} {self._escape_path(remote_path)}"
            command = self._build_sudo_command(base_command, use_sudo)
            stdin_data = self._get_sudo_stdin(use_sudo)

            try:
                exit_code, stdout, stderr = self._ssh.exec_command(
                    command,
                    timeout=self.connect_timeout,
                    stdin_data=stdin_data,
                )

                if exit_code != 0:
                    continue

                # Parse checksum from output (format: "hash  filename")
                parts = stdout.strip().split()
                if parts:
                    return f"{algorithm}:{parts[0]}"

            except Exception:
                continue

        return None

    def get_remote_size(self, remote_path: str) -> Optional[int]:
        """Get size of remote file/directory."""
        remote_path = normalize_remote_path(remote_path)
        escaped = self._escape_path(remote_path)

        # Try based on sudo setting
        for use_sudo in self._get_sudo_attempts():
            # Build command - for size check we use stat with fallback to du
            base_stat = f"stat -c %s {escaped}"
            base_du = f"du -sb {escaped}"

            if use_sudo and self.sudo_password:
                # With password, use sudo -S for both parts
                command = f"sudo -S {base_stat} 2>/dev/null || sudo -S {base_du} 2>/dev/null | cut -f1"
            elif use_sudo:
                command = f"sudo {base_stat} 2>/dev/null || sudo {base_du} 2>/dev/null | cut -f1"
            else:
                command = f"{base_stat} 2>/dev/null || {base_du} 2>/dev/null | cut -f1"

            stdin_data = self._get_sudo_stdin(use_sudo)

            try:
                exit_code, stdout, _ = self._ssh.exec_command(
                    command,
                    timeout=self.connect_timeout,
                    stdin_data=stdin_data,
                )

                if exit_code == 0 and stdout.strip():
                    return int(stdout.strip().split()[0])

            except Exception:
                continue

        return None

    def path_exists(self, remote_path: str) -> bool:
        """Check if remote path exists."""
        remote_path = normalize_remote_path(remote_path)
        escaped_path = self._escape_path(remote_path)

        # Try based on sudo setting
        for use_sudo in self._get_sudo_attempts():
            command = self._build_sudo_command(f"test -e {escaped_path}", use_sudo)
            stdin_data = self._get_sudo_stdin(use_sudo)

            try:
                exit_code, _, _ = self._ssh.exec_command(
                    command,
                    timeout=self.connect_timeout,
                    stdin_data=stdin_data,
                )
                if exit_code == 0:
                    return True
            except Exception:
                continue

        return False

    def is_directory(self, remote_path: str) -> bool:
        """Check if remote path is a directory."""
        remote_path = normalize_remote_path(remote_path)
        escaped_path = self._escape_path(remote_path)

        # Try based on sudo setting
        for use_sudo in self._get_sudo_attempts():
            command = self._build_sudo_command(f"test -d {escaped_path}", use_sudo)
            stdin_data = self._get_sudo_stdin(use_sudo)

            try:
                exit_code, _, _ = self._ssh.exec_command(
                    command,
                    timeout=self.connect_timeout,
                    stdin_data=stdin_data,
                )
                if exit_code == 0:
                    return True
            except Exception:
                continue

        return False

    def list_directory(
        self,
        remote_path: str,
        pattern: str = "*",
    ) -> List[Dict[str, Any]]:
        """List directory contents with metadata."""
        remote_path = normalize_remote_path(remote_path)

        # Try based on sudo setting
        for use_sudo in self._get_sudo_attempts():
            base_command = (
                f"find {self._escape_path(remote_path)} -maxdepth 1 "
                f"-name {self._escape_pattern(pattern)} "
                f"-exec stat -c '%n|%s|%Y|%F' {{}} \\;"
            )
            command = self._build_sudo_command(base_command, use_sudo)
            stdin_data = self._get_sudo_stdin(use_sudo)

            try:
                exit_code, stdout, _ = self._ssh.exec_command(
                    command,
                    timeout=self.connect_timeout,
                    stdin_data=stdin_data,
                )

                if exit_code != 0:
                    continue

                results = []
                for line in stdout.strip().split("\n"):
                    if not line or "|" not in line:
                        continue

                    parts = line.split("|")
                    if len(parts) >= 4:
                        name = parts[0]
                        # Skip the directory itself
                        if name.rstrip("/") == remote_path.rstrip("/"):
                            continue

                        results.append({
                            "name": os.path.basename(name),
                            "path": name,
                            "size": int(parts[1]) if parts[1].isdigit() else 0,
                            "mtime": int(parts[2]) if parts[2].isdigit() else 0,
                            "type": "directory" if "directory" in parts[3] else "file",
                        })

                return results

            except Exception:
                continue

        return []

    def _escape_path(self, path: str) -> str:
        """Escape path for shell command."""
        # Use single quotes and escape any single quotes in path
        return "'" + path.replace("'", "'\\''") + "'"

    def _escape_pattern(self, pattern: str) -> str:
        """Escape glob pattern for shell command."""
        return "'" + pattern.replace("'", "'\\''") + "'"

    def _adjust_tar_member_path(self, member_name: str, base_path: str) -> str:
        """Adjust tar member path for extraction."""
        # Remove leading base path
        base = base_path.lstrip("/")
        if member_name.startswith(base):
            member_name = member_name[len(base):].lstrip("/")
        return member_name or "."

    def _get_sudo_error(self, remote_path: str) -> str:
        """Get specific sudo error message."""
        # Try to determine the specific error
        test_cmd = f"sudo cat {self._escape_path(remote_path)} 2>&1 | head -1"

        try:
            _, stdout, _ = self._ssh.exec_command(test_cmd, timeout=10)
            output = stdout.lower()

            if "password" in output:
                raise SudoPasswordRequiredError(
                    "sudo requires a password. Configure NOPASSWD in sudoers.",
                    details={"remote_path": remote_path},
                )
            if "not allowed" in output or "not permitted" in output:
                raise SudoNotAllowedError(
                    f"sudo command not allowed for path: {remote_path}",
                    details={"remote_path": remote_path},
                )
            if "no such file" in output or "cannot open" in output:
                raise FileNotFoundError(
                    f"Remote file not found: {remote_path}",
                    details={"remote_path": remote_path},
                )
            if "permission denied" in output:
                raise FilePermissionDeniedError(
                    f"Permission denied: {remote_path}",
                    details={"remote_path": remote_path},
                )

            return stdout.strip() or "Unknown error"

        except (SudoPasswordRequiredError, SudoNotAllowedError,
                FileNotFoundError, FilePermissionDeniedError):
            raise
        except Exception:
            return "Unknown error"
