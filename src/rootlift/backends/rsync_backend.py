"""Rsync-based backend for file transfers."""

import os
import shutil
import subprocess
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from rootlift.backends.base import BaseBackend, ProgressCallback, TransferResult
from rootlift.exceptions import (
    BackendUnavailableError,
    FileNotFoundError,
    RsyncNotFoundError,
    TransferError,
)
from rootlift.utils.helpers import ensure_dir, expand_path, is_windows, normalize_remote_path


class RsyncBackend(BaseBackend):
    """Transfer backend using rsync over SSH."""

    name = "rsync"

    def __init__(self, **kwargs: Any) -> None:
        """Initialize rsync backend."""
        super().__init__(**kwargs)
        self._rsync_path: Optional[str] = None
        self._connected = False

    @classmethod
    def is_available(cls) -> bool:
        """Check if rsync is available on this system."""
        if is_windows():
            return False
        return shutil.which("rsync") is not None

    def connect(self) -> None:
        """Verify rsync is available and test connection."""
        if self._connected:
            return

        # Check if rsync is available
        self._rsync_path = shutil.which("rsync")
        if not self._rsync_path:
            raise RsyncNotFoundError(
                "rsync not found on this system. Install rsync or use paramiko backend.",
                details={"platform": os.name},
            )

        # Test SSH connection with a simple command
        ssh_cmd = self._build_ssh_command()
        test_cmd = f"{ssh_cmd} {self.user}@{self.host} 'echo ok'"

        try:
            result = subprocess.run(
                test_cmd,
                shell=True,
                capture_output=True,
                timeout=self.connect_timeout,
                text=True,
            )
            if result.returncode != 0:
                raise TransferError(
                    f"Failed to connect to {self.host}: {result.stderr}",
                    details={"host": self.host, "stderr": result.stderr},
                )
            self._connected = True
        except subprocess.TimeoutExpired:
            raise TransferError(
                f"Connection to {self.host} timed out",
                details={"host": self.host, "timeout": self.connect_timeout},
            )

    def disconnect(self) -> None:
        """No persistent connection for rsync."""
        self._connected = False

    def is_connected(self) -> bool:
        """Check if backend is ready."""
        return self._connected

    def fetch_file(
        self,
        remote_path: str,
        local_path: str,
        progress_callback: Optional[ProgressCallback] = None,
    ) -> TransferResult:
        """Download a single file using rsync."""
        return self._rsync_transfer(
            remote_path=remote_path,
            local_path=local_path,
            is_directory=False,
            progress_callback=progress_callback,
        )

    def fetch_directory(
        self,
        remote_path: str,
        local_path: str,
        exclude: Optional[List[str]] = None,
        progress_callback: Optional[ProgressCallback] = None,
    ) -> TransferResult:
        """Download directory using rsync."""
        return self._rsync_transfer(
            remote_path=remote_path,
            local_path=local_path,
            is_directory=True,
            exclude=exclude,
            progress_callback=progress_callback,
        )

    def _rsync_transfer(
        self,
        remote_path: str,
        local_path: str,
        is_directory: bool = False,
        exclude: Optional[List[str]] = None,
        progress_callback: Optional[ProgressCallback] = None,
    ) -> TransferResult:
        """Execute rsync transfer."""
        started_at = datetime.now()
        remote_path = normalize_remote_path(remote_path)
        local_path_obj = Path(local_path)

        # Ensure local directory exists
        if is_directory:
            ensure_dir(local_path_obj)
        else:
            ensure_dir(local_path_obj.parent)

        try:
            # Build rsync command
            cmd = self._build_rsync_command(
                remote_path=remote_path,
                local_path=str(local_path_obj),
                is_directory=is_directory,
                exclude=exclude,
            )

            # Execute rsync with progress parsing
            bytes_transferred = 0
            process = subprocess.Popen(
                cmd,
                shell=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )

            # Read output for progress (simplified)
            stdout, stderr = process.communicate(timeout=self.transfer_timeout)

            if process.returncode != 0:
                error_msg = self._parse_rsync_error(stderr, process.returncode)
                raise TransferError(
                    f"rsync failed: {error_msg}",
                    details={
                        "remote_path": remote_path,
                        "return_code": process.returncode,
                        "stderr": stderr,
                    },
                )

            # Parse transferred bytes from output
            bytes_transferred = self._parse_rsync_bytes(stdout)

            completed_at = datetime.now()
            duration = (completed_at - started_at).total_seconds()

            return TransferResult(
                success=True,
                remote_path=remote_path,
                local_path=str(local_path_obj),
                bytes_transferred=bytes_transferred,
                duration_seconds=duration,
                backend=self.name,
                started_at=started_at,
                completed_at=completed_at,
            )

        except subprocess.TimeoutExpired:
            completed_at = datetime.now()
            duration = (completed_at - started_at).total_seconds()
            return TransferResult(
                success=False,
                remote_path=remote_path,
                local_path=str(local_path_obj),
                error=f"Transfer timed out after {self.transfer_timeout}s",
                duration_seconds=duration,
                backend=self.name,
                started_at=started_at,
                completed_at=completed_at,
            )
        except TransferError:
            raise
        except Exception as e:
            completed_at = datetime.now()
            duration = (completed_at - started_at).total_seconds()
            return TransferResult(
                success=False,
                remote_path=remote_path,
                local_path=str(local_path_obj),
                error=str(e),
                duration_seconds=duration,
                backend=self.name,
                started_at=started_at,
                completed_at=completed_at,
            )

    def _build_rsync_command(
        self,
        remote_path: str,
        local_path: str,
        is_directory: bool = False,
        exclude: Optional[List[str]] = None,
    ) -> str:
        """Build rsync command string."""
        parts = [self._rsync_path or "rsync"]

        # Basic options
        parts.append("-avz")  # archive, verbose, compress
        parts.append("--progress")

        # Use sudo on remote
        parts.append('--rsync-path="sudo rsync"')

        # SSH command
        ssh_cmd = self._build_ssh_command()
        parts.append(f'-e "{ssh_cmd}"')

        # Bandwidth limit
        if self.bandwidth_limit > 0:
            parts.append(f"--bwlimit={self.bandwidth_limit}")

        # Exclude patterns
        if exclude:
            for pattern in exclude:
                parts.append(f"--exclude='{pattern}'")

        # Add trailing slash for directory sync
        if is_directory and not remote_path.endswith("/"):
            remote_path += "/"

        # Source and destination
        source = f"{self.user}@{self.host}:{remote_path}"
        parts.append(f"'{source}'")
        parts.append(f"'{local_path}'")

        return " ".join(parts)

    def _build_ssh_command(self) -> str:
        """Build SSH command for rsync -e option."""
        parts = ["ssh"]

        # Port
        if self.port != 22:
            parts.append(f"-p {self.port}")

        # Key file
        if self.key_path:
            key_path = expand_path(self.key_path)
            parts.append(f"-i '{key_path}'")

        # Host key checking
        if self.host_key_check == "disable":
            parts.append("-o StrictHostKeyChecking=no")
            parts.append("-o UserKnownHostsFile=/dev/null")
        elif self.host_key_check == "warn":
            parts.append("-o StrictHostKeyChecking=no")
        else:
            parts.append("-o StrictHostKeyChecking=yes")

        # Connection timeout
        parts.append(f"-o ConnectTimeout={self.connect_timeout}")

        # Disable password prompt
        parts.append("-o BatchMode=yes")

        return " ".join(parts)

    def get_remote_checksum(
        self,
        remote_path: str,
        algorithm: str = "sha256",
    ) -> Optional[str]:
        """Get checksum of remote file via SSH."""
        remote_path = normalize_remote_path(remote_path)

        checksum_cmd = {
            "md5": "md5sum",
            "sha256": "sha256sum",
            "sha512": "sha512sum",
        }.get(algorithm, "sha256sum")

        ssh_cmd = self._build_ssh_command()
        cmd = f"{ssh_cmd} {self.user}@{self.host} 'sudo {checksum_cmd} \"{remote_path}\"'"

        try:
            result = subprocess.run(
                cmd,
                shell=True,
                capture_output=True,
                timeout=self.connect_timeout,
                text=True,
            )

            if result.returncode == 0:
                parts = result.stdout.strip().split()
                if parts:
                    return f"{algorithm}:{parts[0]}"
            return None
        except Exception:
            return None

    def get_remote_size(self, remote_path: str) -> Optional[int]:
        """Get size of remote file/directory via SSH."""
        remote_path = normalize_remote_path(remote_path)

        ssh_cmd = self._build_ssh_command()
        cmd = f"{ssh_cmd} {self.user}@{self.host} 'sudo du -sb \"{remote_path}\" | cut -f1'"

        try:
            result = subprocess.run(
                cmd,
                shell=True,
                capture_output=True,
                timeout=self.connect_timeout,
                text=True,
            )

            if result.returncode == 0 and result.stdout.strip():
                return int(result.stdout.strip())
            return None
        except Exception:
            return None

    def path_exists(self, remote_path: str) -> bool:
        """Check if remote path exists."""
        remote_path = normalize_remote_path(remote_path)

        ssh_cmd = self._build_ssh_command()
        cmd = f"{ssh_cmd} {self.user}@{self.host} 'sudo test -e \"{remote_path}\"'"

        try:
            result = subprocess.run(
                cmd,
                shell=True,
                capture_output=True,
                timeout=self.connect_timeout,
            )
            return result.returncode == 0
        except Exception:
            return False

    def is_directory(self, remote_path: str) -> bool:
        """Check if remote path is a directory."""
        remote_path = normalize_remote_path(remote_path)

        ssh_cmd = self._build_ssh_command()
        cmd = f"{ssh_cmd} {self.user}@{self.host} 'sudo test -d \"{remote_path}\"'"

        try:
            result = subprocess.run(
                cmd,
                shell=True,
                capture_output=True,
                timeout=self.connect_timeout,
            )
            return result.returncode == 0
        except Exception:
            return False

    def list_directory(
        self,
        remote_path: str,
        pattern: str = "*",
    ) -> List[Dict[str, Any]]:
        """List directory contents with metadata."""
        remote_path = normalize_remote_path(remote_path)

        ssh_cmd = self._build_ssh_command()
        cmd = (
            f"{ssh_cmd} {self.user}@{self.host} "
            f"'sudo find \"{remote_path}\" -maxdepth 1 -name \"{pattern}\" "
            f"-exec stat -c \"%n|%s|%Y|%F\" {{}} \\;'"
        )

        try:
            result = subprocess.run(
                cmd,
                shell=True,
                capture_output=True,
                timeout=self.connect_timeout,
                text=True,
            )

            if result.returncode != 0:
                return []

            results = []
            for line in result.stdout.strip().split("\n"):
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
            return []

    def _parse_rsync_error(self, stderr: str, return_code: int) -> str:
        """Parse rsync error output."""
        # Common rsync error codes
        error_codes = {
            1: "Syntax or usage error",
            2: "Protocol incompatibility",
            3: "Errors selecting input/output files, dirs",
            4: "Requested action not supported",
            5: "Error starting client-server protocol",
            10: "Error in socket I/O",
            11: "Error in file I/O",
            12: "Error in rsync protocol data stream",
            13: "Errors with program diagnostics",
            14: "Error in IPC code",
            20: "Received SIGUSR1 or SIGINT",
            21: "Some error returned by waitpid()",
            22: "Error allocating core memory buffers",
            23: "Partial transfer due to error",
            24: "Partial transfer due to vanished source files",
            25: "The --max-delete limit stopped deletions",
            30: "Timeout in data send/receive",
            35: "Timeout waiting for daemon connection",
        }

        base_msg = error_codes.get(return_code, f"Unknown error (code {return_code})")

        if stderr:
            return f"{base_msg}: {stderr.strip()[:200]}"
        return base_msg

    def _parse_rsync_bytes(self, stdout: str) -> int:
        """Parse transferred bytes from rsync output."""
        import re

        # Look for "sent X bytes  received Y bytes" pattern
        match = re.search(r'sent\s+([\d,]+)\s+bytes\s+received\s+([\d,]+)\s+bytes', stdout)
        if match:
            sent = int(match.group(1).replace(",", ""))
            received = int(match.group(2).replace(",", ""))
            return received  # We're downloading, so received is what matters

        # Alternative: look for total size
        match = re.search(r'total size is\s+([\d,]+)', stdout)
        if match:
            return int(match.group(1).replace(",", ""))

        return 0
