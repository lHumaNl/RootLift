"""SSH host key verification."""

import hashlib
from enum import Enum
from pathlib import Path
from typing import Optional

import paramiko

from rootlift.exceptions import HostKeyMismatchError, HostKeyUnknownError
from rootlift.utils.helpers import expand_path


class HostKeyPolicy(str, Enum):
    """Host key verification policies."""

    STRICT = "strict"
    WARN = "warn"
    DISABLE = "disable"


class HostKeyVerifier:
    """Verifies SSH host keys."""

    def __init__(
        self,
        policy: HostKeyPolicy = HostKeyPolicy.STRICT,
        known_hosts_file: Optional[str] = None,
    ) -> None:
        """
        Initialize host key verifier.

        Args:
            policy: Host key verification policy
            known_hosts_file: Path to known_hosts file
        """
        self.policy = policy
        self.known_hosts_file = known_hosts_file
        self._known_hosts: Optional[paramiko.HostKeys] = None

    def load_known_hosts(self) -> None:
        """Load known_hosts file."""
        self._known_hosts = paramiko.HostKeys()

        if self.known_hosts_file:
            path = expand_path(self.known_hosts_file)
            if path.exists():
                self._known_hosts.load(str(path))
            return

        # Try default locations
        default_paths = [
            "~/.ssh/known_hosts",
            "/etc/ssh/ssh_known_hosts",
        ]

        for known_hosts_path in default_paths:
            path = expand_path(known_hosts_path)
            if path.exists():
                try:
                    self._known_hosts.load(str(path))
                except Exception:
                    pass

    def verify(
        self,
        hostname: str,
        key: paramiko.PKey,
        port: int = 22,
    ) -> bool:
        """
        Verify host key.

        Args:
            hostname: Remote hostname
            key: Host's public key
            port: SSH port

        Returns:
            True if verified

        Raises:
            HostKeyMismatchError: If key doesn't match known host
            HostKeyUnknownError: If host is unknown (strict mode)
        """
        if self.policy == HostKeyPolicy.DISABLE:
            return True

        if self._known_hosts is None:
            self.load_known_hosts()

        # Check if we have a key for this host
        known_key = self._known_hosts.lookup(hostname)

        if known_key is None:
            # Also try with port suffix
            known_key = self._known_hosts.lookup(f"[{hostname}]:{port}")

        if known_key is None:
            if self.policy == HostKeyPolicy.STRICT:
                raise HostKeyUnknownError(
                    f"Host '{hostname}' not found in known_hosts. "
                    "Cannot verify host identity in strict mode.",
                    details={
                        "hostname": hostname,
                        "key_fingerprint": self.get_fingerprint(key),
                    },
                )
            # Warn mode - allow but log
            return True

        # Verify key matches
        key_type = key.get_name()
        if key_type in known_key:
            if known_key[key_type] == key:
                return True
            else:
                raise HostKeyMismatchError(
                    f"Host key for '{hostname}' has changed! "
                    "This could indicate a man-in-the-middle attack.",
                    details={
                        "hostname": hostname,
                        "expected_fingerprint": self.get_fingerprint(known_key[key_type]),
                        "received_fingerprint": self.get_fingerprint(key),
                    },
                )

        # Key type not in known_hosts
        if self.policy == HostKeyPolicy.STRICT:
            raise HostKeyUnknownError(
                f"No {key_type} key for '{hostname}' in known_hosts.",
                details={
                    "hostname": hostname,
                    "key_type": key_type,
                    "key_fingerprint": self.get_fingerprint(key),
                },
            )

        return True

    @staticmethod
    def get_fingerprint(key: paramiko.PKey) -> str:
        """
        Get SHA256 fingerprint of key.

        Args:
            key: SSH public key

        Returns:
            Fingerprint string like "SHA256:abc123..."
        """
        import base64

        key_bytes = key.asbytes()
        digest = hashlib.sha256(key_bytes).digest()
        fingerprint = base64.b64encode(digest).decode("ascii").rstrip("=")
        return f"SHA256:{fingerprint}"

    def add_host_key(
        self,
        hostname: str,
        key: paramiko.PKey,
        save: bool = True,
    ) -> None:
        """
        Add host key to known_hosts.

        Args:
            hostname: Remote hostname
            key: Host's public key
            save: Whether to save to file
        """
        if self._known_hosts is None:
            self.load_known_hosts()

        self._known_hosts.add(hostname, key.get_name(), key)

        if save:
            self._save_known_hosts()

    def _save_known_hosts(self) -> None:
        """Save known_hosts to file."""
        if self._known_hosts is None:
            return

        if self.known_hosts_file:
            path = expand_path(self.known_hosts_file)
        else:
            path = expand_path("~/.ssh/known_hosts")

        # Ensure directory exists
        path.parent.mkdir(parents=True, exist_ok=True)

        self._known_hosts.save(str(path))


class AutoAddHostKeyPolicy(paramiko.MissingHostKeyPolicy):
    """Policy that auto-adds unknown host keys (warn mode)."""

    def __init__(self, verifier: HostKeyVerifier) -> None:
        """Initialize with verifier."""
        self.verifier = verifier

    def missing_host_key(
        self,
        client: paramiko.SSHClient,
        hostname: str,
        key: paramiko.PKey,
    ) -> None:
        """Handle missing host key."""
        # Log warning
        fingerprint = HostKeyVerifier.get_fingerprint(key)
        import logging
        logging.warning(
            f"Unknown host key for {hostname}: {fingerprint}. "
            "Adding to known_hosts."
        )

        # Add to verifier
        self.verifier.add_host_key(hostname, key)


class StrictHostKeyPolicy(paramiko.MissingHostKeyPolicy):
    """Policy that rejects unknown host keys (strict mode)."""

    def missing_host_key(
        self,
        client: paramiko.SSHClient,
        hostname: str,
        key: paramiko.PKey,
    ) -> None:
        """Handle missing host key."""
        fingerprint = HostKeyVerifier.get_fingerprint(key)
        raise HostKeyUnknownError(
            f"Host '{hostname}' not found in known_hosts. "
            f"Key fingerprint: {fingerprint}",
            details={
                "hostname": hostname,
                "key_fingerprint": fingerprint,
                "key_type": key.get_name(),
            },
        )
