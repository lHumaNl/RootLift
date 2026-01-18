"""Credential resolution and management."""

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from rootlift.exceptions import CredentialNotFoundError, CredentialResolutionError
from rootlift.utils.helpers import expand_path


@dataclass
class Credential:
    """Resolved credential for SSH connection."""

    user: str = ""
    ssh_key_path: Optional[str] = None
    ssh_key_content: Optional[str] = None
    ssh_key_passphrase: Optional[str] = None
    port: int = 22
    sudo_password: Optional[str] = None

    def has_key(self) -> bool:
        """Check if credential has an SSH key."""
        return bool(self.ssh_key_path or self.ssh_key_content)

    def get_key_path(self) -> Optional[Path]:
        """Get expanded key path."""
        if self.ssh_key_path:
            return expand_path(self.ssh_key_path)
        return None

    def has_sudo_password(self) -> bool:
        """Check if credential has a sudo password."""
        return bool(self.sudo_password)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary (without sensitive data)."""
        return {
            "user": self.user,
            "has_key": self.has_key(),
            "has_passphrase": bool(self.ssh_key_passphrase),
            "has_sudo_password": self.has_sudo_password(),
            "port": self.port,
        }


@dataclass
class CredentialSource:
    """Source for credential resolution."""

    type: str  # file, env, vault, aws-secrets-manager
    config: Dict[str, Any] = field(default_factory=dict)
    enabled: bool = True
    required: bool = False


class CredentialResolver:
    """Resolves credentials from multiple sources."""

    def __init__(
        self,
        sources: Optional[List[CredentialSource]] = None,
        cli_args: Optional[Dict[str, str]] = None,
    ) -> None:
        """
        Initialize credential resolver.

        Args:
            sources: List of credential sources in priority order
            cli_args: CLI arguments (--arg:name=value)
        """
        self.sources = sources or []
        self.cli_args = cli_args or {}
        self._cache: Dict[str, Credential] = {}
        self._credentials_data: Dict[str, Dict[str, Any]] = {}

    def add_credentials_data(self, data: Dict[str, Dict[str, Any]]) -> None:
        """Add credentials data from file or config."""
        self._credentials_data.update(data)

    def resolve(
        self,
        credential_name: str,
        defaults: Optional[Dict[str, Any]] = None,
    ) -> Credential:
        """
        Resolve credential by name.

        Args:
            credential_name: Name of credential to resolve
            defaults: Default values

        Returns:
            Resolved Credential object

        Raises:
            CredentialNotFoundError: If credential cannot be found
            CredentialResolutionError: If resolution fails
        """
        # Check cache
        cache_key = credential_name
        if cache_key in self._cache:
            return self._cache[cache_key]

        defaults = defaults or {}

        # Start with defaults
        credential = Credential(
            user=defaults.get("user", ""),
            ssh_key_path=defaults.get("key"),
            port=defaults.get("port", 22),
        )

        # Try to resolve from credentials data
        if credential_name in self._credentials_data:
            cred_data = self._credentials_data[credential_name]
            credential = self._apply_credential_data(credential, cred_data)

        # Apply environment variable overrides
        credential = self._apply_env_overrides(credential, credential_name)

        # Apply CLI argument overrides
        credential = self._apply_cli_overrides(credential, credential_name)

        # Validate
        if not credential.user:
            # Try to get from environment or default
            credential.user = os.environ.get("USER", os.environ.get("USERNAME", ""))

        # Cache and return
        self._cache[cache_key] = credential
        return credential

    def resolve_for_host(
        self,
        host_config: Dict[str, Any],
        defaults: Optional[Dict[str, Any]] = None,
    ) -> Credential:
        """
        Resolve credential for a host configuration.

        Args:
            host_config: Host configuration dict
            defaults: Default values

        Returns:
            Resolved Credential object
        """
        defaults = defaults or {}

        # Check if host has credential reference
        credential_name = host_config.get("credential")
        if credential_name:
            credential = self.resolve(credential_name, defaults)
        else:
            # Use defaults
            credential = Credential(
                user=defaults.get("user", ""),
                ssh_key_path=defaults.get("key"),
                port=defaults.get("port", 22),
            )

        # Apply host-specific overrides
        if host_config.get("user"):
            credential.user = host_config["user"]
        if host_config.get("key"):
            credential.ssh_key_path = host_config["key"]
        if host_config.get("port"):
            credential.port = host_config["port"]

        # Apply credential_override
        override = host_config.get("credential_override", {})
        if override.get("user"):
            credential.user = override["user"]
        if override.get("key"):
            credential.ssh_key_path = override["key"]

        return credential

    def _apply_credential_data(
        self,
        credential: Credential,
        data: Dict[str, Any],
    ) -> Credential:
        """Apply credential data from file."""
        if data.get("user"):
            credential.user = data["user"]
        if data.get("default_user"):
            credential.user = data["default_user"]

        if data.get("ssh_key"):
            credential.ssh_key_path = data["ssh_key"]
        if data.get("ssh_key_content"):
            credential.ssh_key_content = data["ssh_key_content"]
        if data.get("ssh_key_passphrase"):
            credential.ssh_key_passphrase = data["ssh_key_passphrase"]

        if data.get("port"):
            credential.port = data["port"]

        if data.get("sudo_password"):
            credential.sudo_password = data["sudo_password"]

        return credential

    def _apply_env_overrides(
        self,
        credential: Credential,
        credential_name: str,
    ) -> Credential:
        """Apply environment variable overrides."""
        # Normalize credential name for env var (hyphens to underscores, uppercase)
        env_prefix = f"ROOTLIFT_CRED_{credential_name.upper().replace('-', '_')}_"

        # Check for env vars
        if env_key := os.environ.get(f"{env_prefix}KEY"):
            credential.ssh_key_path = env_key
        if env_content := os.environ.get(f"{env_prefix}KEY_CONTENT"):
            credential.ssh_key_content = env_content
        if env_pass := os.environ.get(f"{env_prefix}PASSPHRASE"):
            credential.ssh_key_passphrase = env_pass
        if env_user := os.environ.get(f"{env_prefix}USER"):
            credential.user = env_user
        if env_port := os.environ.get(f"{env_prefix}PORT"):
            try:
                credential.port = int(env_port)
            except ValueError:
                pass
        if env_sudo_pass := os.environ.get(f"{env_prefix}SUDO_PASSWORD"):
            credential.sudo_password = env_sudo_pass

        # Also check global ROOTLIFT_SUDO_PASSWORD
        if not credential.sudo_password:
            if global_sudo_pass := os.environ.get("ROOTLIFT_SUDO_PASSWORD"):
                credential.sudo_password = global_sudo_pass

        return credential

    def _apply_cli_overrides(
        self,
        credential: Credential,
        credential_name: str,
    ) -> Credential:
        """Apply CLI argument overrides."""
        # Check for global CLI args
        if self.cli_args.get("user"):
            credential.user = self.cli_args["user"]
        if self.cli_args.get("key"):
            key_value = self.cli_args["key"]
            # Check if it's a file path or content
            if key_value.startswith("@"):
                credential.ssh_key_path = key_value[1:]
            elif key_value.startswith("-----BEGIN"):
                credential.ssh_key_content = key_value
            else:
                credential.ssh_key_path = key_value
        if self.cli_args.get("key_passphrase"):
            credential.ssh_key_passphrase = self.cli_args["key_passphrase"]
        if self.cli_args.get("port"):
            try:
                credential.port = int(self.cli_args["port"])
            except ValueError:
                pass
        if self.cli_args.get("sudo_password"):
            credential.sudo_password = self.cli_args["sudo_password"]

        return credential

    def clear_cache(self) -> None:
        """Clear credential cache."""
        self._cache.clear()
