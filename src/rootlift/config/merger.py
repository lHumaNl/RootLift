"""Configuration merging logic."""

import os
from dataclasses import asdict, fields
from typing import Any, Dict, Optional, TypeVar

from rootlift.config.models import (
    Config,
    Defaults,
    HostConfig,
    JobConfig,
    BackendType,
    ChecksumType,
    HostKeyCheckMode,
    LogLevel,
    LogFormat,
)


T = TypeVar("T")


# Environment variable mapping
ENV_VAR_MAPPING = {
    "ROOTLIFT_HOST": "host",
    "ROOTLIFT_USER": "user",
    "ROOTLIFT_PORT": "port",
    "ROOTLIFT_SSH_KEY": "key",
    "ROOTLIFT_TIMEOUT": "transfer_timeout",
    "ROOTLIFT_CONNECT_TIMEOUT": "connect_timeout",
    "ROOTLIFT_RETRIES": "retries",
    "ROOTLIFT_BACKEND": "backend",
    "ROOTLIFT_CHECKSUM": "checksum",
    "ROOTLIFT_LOG_LEVEL": "log_level",
    "ROOTLIFT_LOG_FORMAT": "log_format",
    "ROOTLIFT_HOST_KEY_CHECK": "host_key_check",
    "ROOTLIFT_BANDWIDTH_LIMIT": "bandwidth_limit",
    "ROOTLIFT_PROFILE": "profile",
}


class ConfigMerger:
    """
    Merge configuration from multiple sources.

    Priority (highest to lowest):
    1. CLI arguments
    2. Environment variables
    3. Job-specific settings
    4. Profile settings (if active)
    5. Host-specific settings
    6. Global defaults
    7. Built-in defaults
    """

    def __init__(self, config: Config) -> None:
        """
        Initialize merger with base config.

        Args:
            config: Loaded configuration object
        """
        self.config = config
        self.active_profile: Optional[str] = None
        self.cli_args: Dict[str, Any] = {}

    def set_profile(self, profile_name: Optional[str]) -> None:
        """Set active profile."""
        if profile_name and profile_name not in self.config.profiles:
            raise ValueError(f"Unknown profile: {profile_name}")
        self.active_profile = profile_name

    def set_cli_args(self, **kwargs: Any) -> None:
        """Set CLI arguments for merging."""
        # Filter out None values
        self.cli_args = {k: v for k, v in kwargs.items() if v is not None}

    def get_effective_defaults(self) -> Dict[str, Any]:
        """Get effective defaults after merging all sources."""
        result = asdict(self.config.defaults)

        # Apply profile defaults
        if self.active_profile:
            profile = self.config.profiles[self.active_profile]
            if profile.defaults:
                result = self._merge_dicts(result, profile.defaults)

        # Apply environment variables
        env_values = self._get_env_values()
        result = self._merge_dicts(result, env_values)

        # Apply CLI args
        result = self._merge_dicts(result, self.cli_args)

        return result

    def get_effective_host_config(
        self,
        host_name: str,
        job: Optional[JobConfig] = None,
    ) -> Dict[str, Any]:
        """
        Get effective configuration for a specific host.

        Args:
            host_name: Name of the host
            job: Optional job config for job-specific overrides

        Returns:
            Merged configuration dictionary
        """
        # Start with defaults
        result = self.get_effective_defaults()

        # Get host config
        host_config = self.config.get_host(host_name)
        if not host_config:
            raise ValueError(f"Unknown host: {host_name}")

        # Apply host-specific settings
        host_dict = {
            "address": host_config.address,
        }
        if host_config.user:
            host_dict["user"] = host_config.user
        if host_config.port:
            host_dict["port"] = host_config.port
        if host_config.key:
            host_dict["key"] = host_config.key
        if host_config.connect_timeout:
            host_dict["connect_timeout"] = host_config.connect_timeout

        result = self._merge_dicts(result, host_dict)

        # Apply profile host overrides
        if self.active_profile:
            profile = self.config.profiles[self.active_profile]
            if profile.hosts and host_name in profile.hosts:
                result = self._merge_dicts(result, profile.hosts[host_name])

        # Apply job-specific settings
        if job:
            job_overrides: Dict[str, Any] = {}
            if job.timeout:
                job_overrides["transfer_timeout"] = job.timeout
            if job.retries:
                job_overrides["retries"] = job.retries
            if job.bandwidth_limit:
                job_overrides["bandwidth_limit"] = job.bandwidth_limit
            if job.checksum:
                job_overrides["checksum"] = job.checksum.value
            if job.credential_override:
                job_overrides.update(job.credential_override)

            result = self._merge_dicts(result, job_overrides)

        # Apply CLI args (highest priority)
        result = self._merge_dicts(result, self.cli_args)

        return result

    def get_hosts_for_job(self, job: JobConfig) -> list[str]:
        """
        Get list of host names for a job.

        Args:
            job: Job configuration

        Returns:
            List of host names
        """
        hosts: list[str] = []

        # Single host
        if job.host:
            hosts.append(job.host)

        # Multiple hosts
        if job.hosts:
            hosts.extend(job.hosts)

        # Host group
        if job.host_group:
            group = self.config.host_groups.get(job.host_group)
            if group:
                for host_entry in group.hosts:
                    name = host_entry.get("name", host_entry.get("address", ""))
                    if name:
                        hosts.append(name)

        # Multiple host groups
        for group_name in job.host_groups:
            group = self.config.host_groups.get(group_name)
            if group:
                for host_entry in group.hosts:
                    name = host_entry.get("name", host_entry.get("address", ""))
                    if name:
                        hosts.append(name)

        return hosts

    def _get_env_values(self) -> Dict[str, Any]:
        """Get values from environment variables."""
        result: Dict[str, Any] = {}

        for env_var, config_key in ENV_VAR_MAPPING.items():
            value = os.environ.get(env_var)
            if value is not None:
                # Convert types as needed
                if config_key == "port":
                    result[config_key] = int(value)
                elif config_key in ("transfer_timeout", "connect_timeout", "retries"):
                    result[config_key] = int(value)
                elif config_key == "bandwidth_limit":
                    result[config_key] = int(value)
                elif config_key == "backend":
                    result[config_key] = value.lower()
                elif config_key == "checksum":
                    result[config_key] = value.lower()
                elif config_key == "log_level":
                    result[config_key] = value.lower()
                elif config_key == "log_format":
                    result[config_key] = value.lower()
                elif config_key == "host_key_check":
                    result[config_key] = value.lower()
                else:
                    result[config_key] = value

        return result

    @staticmethod
    def _merge_dicts(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
        """
        Merge two dictionaries, with override taking precedence.

        Args:
            base: Base dictionary
            override: Override dictionary

        Returns:
            Merged dictionary
        """
        result = base.copy()
        for key, value in override.items():
            if value is not None:
                result[key] = value
        return result


def merge_cli_with_config(
    config: Config,
    profile: Optional[str] = None,
    **cli_args: Any,
) -> ConfigMerger:
    """
    Create a ConfigMerger with CLI arguments applied.

    Args:
        config: Base configuration
        profile: Active profile name
        **cli_args: CLI arguments

    Returns:
        Configured ConfigMerger
    """
    merger = ConfigMerger(config)
    merger.set_profile(profile)
    merger.set_cli_args(**cli_args)
    return merger
