"""Credential source implementations."""

import os
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Dict, Optional

import yaml

from rootlift.exceptions import CredentialResolutionError
from rootlift.utils.helpers import expand_path


class CredentialSource(ABC):
    """Base class for credential sources."""

    source_type: str = "base"

    @abstractmethod
    def get_credential(self, name: str) -> Optional[Dict[str, Any]]:
        """
        Get credential by name.

        Args:
            name: Credential name

        Returns:
            Credential data dict or None if not found
        """
        pass

    @abstractmethod
    def is_available(self) -> bool:
        """Check if source is available."""
        pass


class FileCredentialSource(CredentialSource):
    """Load credentials from YAML file."""

    source_type = "file"

    def __init__(self, file_path: str, required: bool = False) -> None:
        """
        Initialize file credential source.

        Args:
            file_path: Path to credentials file
            required: Whether file must exist
        """
        self.file_path = expand_path(file_path)
        self.required = required
        self._data: Optional[Dict[str, Any]] = None
        self._loaded = False

    def _load(self) -> None:
        """Load credentials file."""
        if self._loaded:
            return

        self._loaded = True

        if not self.file_path.exists():
            if self.required:
                raise CredentialResolutionError(
                    f"Required credentials file not found: {self.file_path}",
                    details={"file_path": str(self.file_path)},
                )
            return

        # Check file permissions (should be 600)
        if os.name != "nt":  # Not Windows
            mode = self.file_path.stat().st_mode & 0o777
            if mode > 0o600:
                import warnings
                warnings.warn(
                    f"Credentials file {self.file_path} has insecure permissions "
                    f"({oct(mode)}). Should be 600.",
                    UserWarning,
                )

        try:
            with open(self.file_path, "r", encoding="utf-8") as f:
                self._data = yaml.safe_load(f) or {}
        except Exception as e:
            raise CredentialResolutionError(
                f"Failed to load credentials file: {e}",
                details={"file_path": str(self.file_path), "error": str(e)},
            ) from e

    def get_credential(self, name: str) -> Optional[Dict[str, Any]]:
        """Get credential by name from file."""
        self._load()

        if not self._data:
            return None

        credentials = self._data.get("credentials", {})
        return credentials.get(name)

    def is_available(self) -> bool:
        """Check if file exists."""
        return self.file_path.exists()

    def get_all_credentials(self) -> Dict[str, Dict[str, Any]]:
        """Get all credentials from file."""
        self._load()
        if not self._data:
            return {}
        return self._data.get("credentials", {})


class EnvCredentialSource(CredentialSource):
    """Load credentials from environment variables."""

    source_type = "env"

    def __init__(self, prefix: str = "ROOTLIFT_CRED_") -> None:
        """
        Initialize environment credential source.

        Args:
            prefix: Environment variable prefix
        """
        self.prefix = prefix

    def get_credential(self, name: str) -> Optional[Dict[str, Any]]:
        """Get credential from environment variables."""
        # Normalize name for env var lookup
        env_name = name.upper().replace("-", "_")
        env_prefix = f"{self.prefix}{env_name}_"

        # Check if any env vars exist for this credential
        has_vars = any(
            key.startswith(env_prefix) for key in os.environ
        )

        if not has_vars:
            return None

        credential = {}

        # Map env vars to credential fields
        field_map = {
            "KEY": "ssh_key",
            "KEY_CONTENT": "ssh_key_content",
            "KEY_PATH": "ssh_key",
            "PASSPHRASE": "ssh_key_passphrase",
            "USER": "user",
            "PORT": "port",
        }

        for env_suffix, field_name in field_map.items():
            env_var = f"{env_prefix}{env_suffix}"
            value = os.environ.get(env_var)
            if value:
                # Convert port to int
                if field_name == "port":
                    try:
                        value = int(value)
                    except ValueError:
                        continue
                credential[field_name] = value

        return credential if credential else None

    def is_available(self) -> bool:
        """Environment is always available."""
        return True


class InlineCredentialSource(CredentialSource):
    """Credentials provided inline in config."""

    source_type = "inline"

    def __init__(self, credentials: Dict[str, Dict[str, Any]]) -> None:
        """
        Initialize inline credential source.

        Args:
            credentials: Dictionary of credential name to credential data
        """
        self.credentials = credentials

    def get_credential(self, name: str) -> Optional[Dict[str, Any]]:
        """Get credential from inline data."""
        return self.credentials.get(name)

    def is_available(self) -> bool:
        """Inline source is always available."""
        return True


class ChainedCredentialSource(CredentialSource):
    """Chain multiple credential sources with priority."""

    source_type = "chained"

    def __init__(self, sources: list[CredentialSource]) -> None:
        """
        Initialize chained credential source.

        Args:
            sources: List of sources in priority order (first = highest)
        """
        self.sources = sources

    def get_credential(self, name: str) -> Optional[Dict[str, Any]]:
        """Get credential from first matching source."""
        for source in self.sources:
            if not source.is_available():
                continue
            credential = source.get_credential(name)
            if credential:
                return credential
        return None

    def is_available(self) -> bool:
        """Check if any source is available."""
        return any(s.is_available() for s in self.sources)

    def add_source(self, source: CredentialSource) -> None:
        """Add a source to the chain."""
        self.sources.append(source)
