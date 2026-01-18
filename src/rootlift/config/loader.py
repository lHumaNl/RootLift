"""Configuration file loader."""

import os
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

from rootlift.exceptions import (
    ConfigError,
    ConfigNotFoundError,
    ConfigSyntaxError,
    ConfigValidationError,
)
from rootlift.config.models import Config
from rootlift.utils.helpers import expand_path, expand_env_vars


# Default config file search paths
DEFAULT_CONFIG_PATHS = [
    "./rootlift.yaml",
    "./rootlift.yml",
    "~/.config/rootlift/config.yaml",
    "~/.rootlift.yaml",
]

# Linux/Unix only
if os.name != "nt":
    DEFAULT_CONFIG_PATHS.append("/etc/rootlift/config.yaml")


class ConfigLoader:
    """Load and parse configuration files."""

    def __init__(self, config_path: Optional[str] = None) -> None:
        """
        Initialize config loader.

        Args:
            config_path: Explicit config file path (optional)
        """
        self.config_path = config_path
        self._raw_data: Dict[str, Any] = {}

    def load(self, path: Optional[Path] = None) -> Config:
        """
        Load configuration from file.

        Args:
            path: Optional explicit config file path

        Returns:
            Parsed Config object

        Raises:
            ConfigNotFoundError: If no config file found
            ConfigSyntaxError: If YAML parsing fails
            ConfigValidationError: If config validation fails
        """
        # Find config file
        if path:
            file_path = Path(path)
            if not file_path.exists():
                raise ConfigNotFoundError(f"Config file not found: {file_path}")
        else:
            file_path = self._find_config_file()

        # Load and parse YAML
        raw_data = self._load_yaml(file_path)
        self._raw_data = raw_data

        # Expand environment variables
        expanded_data = self._expand_env_vars(raw_data)

        # Validate structure
        self._validate_structure(expanded_data)

        # Create Config object
        config = Config.from_dict(expanded_data, source_path=file_path)

        return config

    def _find_config_file(self) -> Path:
        """Find configuration file to load."""
        # Explicit path from constructor
        if self.config_path:
            path = expand_path(self.config_path)
            if not path.exists():
                raise ConfigNotFoundError(f"Config file not found: {path}")
            return path

        # Environment variable
        env_path = os.environ.get("ROOTLIFT_CONFIG")
        if env_path:
            path = expand_path(env_path)
            if not path.exists():
                raise ConfigNotFoundError(f"Config file not found: {path}")
            return path

        # Search default paths
        for default_path in DEFAULT_CONFIG_PATHS:
            path = expand_path(default_path)
            if path.exists():
                return path

        raise ConfigNotFoundError(
            "No configuration file found. "
            f"Searched: {', '.join(DEFAULT_CONFIG_PATHS)}"
        )

    def _load_yaml(self, file_path: Path) -> Dict[str, Any]:
        """Load YAML file."""
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f)

            if data is None:
                return {}

            if not isinstance(data, dict):
                raise ConfigSyntaxError(
                    f"Config file must be a YAML mapping, got {type(data).__name__}"
                )

            return data

        except yaml.YAMLError as e:
            raise ConfigSyntaxError(f"YAML parsing error: {e}") from e
        except OSError as e:
            raise ConfigError(f"Failed to read config file: {e}") from e

    def _expand_env_vars(self, data: Any) -> Any:
        """Recursively expand environment variables in config."""
        if isinstance(data, str):
            try:
                return expand_env_vars(data)
            except ValueError:
                # Return as-is if env var not found (might be optional)
                return data

        if isinstance(data, dict):
            return {k: self._expand_env_vars(v) for k, v in data.items()}

        if isinstance(data, list):
            return [self._expand_env_vars(item) for item in data]

        return data

    def load_default(self) -> Optional[Config]:
        """
        Load configuration from default locations.

        Returns:
            Config object or None if not found
        """
        try:
            return self.load()
        except ConfigNotFoundError:
            return None

    def apply_profile(self, config: Config, profile_name: str) -> Config:
        """
        Apply a profile to the configuration.

        Args:
            config: Base configuration
            profile_name: Profile name to apply

        Returns:
            Configuration with profile applied

        Raises:
            ConfigValidationError: If profile not found
        """
        if not config.profiles or profile_name not in config.profiles:
            raise ConfigValidationError(f"Profile not found: {profile_name}")

        profile = config.profiles[profile_name]

        # Apply profile overrides
        if profile.defaults:
            for key, value in profile.defaults.items():
                if hasattr(config.defaults, key):
                    setattr(config.defaults, key, value)

        if profile.hosts:
            for host_name, host_overrides in profile.hosts.items():
                if host_name in config.hosts:
                    host = config.hosts[host_name]
                    for key, value in host_overrides.items():
                        if hasattr(host, key):
                            setattr(host, key, value)

        return config

    def get_search_paths(self) -> List[str]:
        """Get list of config file search paths."""
        return DEFAULT_CONFIG_PATHS.copy()

    def _validate_structure(self, data: Dict[str, Any]) -> None:
        """Validate basic config structure."""
        # Check version
        version = data.get("version")
        if version and version not in ["1", "2"]:
            raise ConfigValidationError(f"Unsupported config version: {version}")

        # Validate hosts section
        hosts = data.get("hosts", {})
        if not isinstance(hosts, dict):
            raise ConfigValidationError("'hosts' must be a mapping")

        for name, host_data in hosts.items():
            if not isinstance(host_data, dict):
                raise ConfigValidationError(f"Host '{name}' must be a mapping")
            if "address" not in host_data:
                raise ConfigValidationError(f"Host '{name}' missing required 'address' field")

        # Validate jobs section
        jobs = data.get("jobs", {})
        if not isinstance(jobs, dict):
            raise ConfigValidationError("'jobs' must be a mapping")

        for name, job_data in jobs.items():
            if not isinstance(job_data, dict):
                raise ConfigValidationError(f"Job '{name}' must be a mapping")

            # Job must have host or hosts
            has_host = any(
                key in job_data
                for key in ["host", "hosts", "host_group", "host_groups"]
            )
            if not has_host:
                raise ConfigValidationError(
                    f"Job '{name}' must specify host, hosts, host_group, or host_groups"
                )

            # Job must have path reference
            has_path = any(
                key in job_data
                for key in ["path", "paths", "inline_path"]
            )
            if not has_path:
                raise ConfigValidationError(
                    f"Job '{name}' must specify path, paths, or inline_path"
                )

        # Validate path references in jobs
        # Support both flat format (paths.name) and nested format (paths.static.name)
        paths_data = data.get("paths", {})
        if "static" in paths_data or "dynamic" in paths_data:
            # Nested format: paths.static.name, paths.dynamic.name
            paths_static = paths_data.get("static", {})
            paths_dynamic = paths_data.get("dynamic", {})
            all_paths = set(paths_static.keys()) | set(paths_dynamic.keys())
        else:
            # Flat format: paths.name (each entry has type, remote, etc.)
            all_paths = set(paths_data.keys())

        for job_name, job_data in jobs.items():
            if "path" in job_data:
                path_ref = job_data["path"]
                if path_ref not in all_paths:
                    raise ConfigValidationError(
                        f"Job '{job_name}' references unknown path '{path_ref}'"
                    )

            for path_ref in job_data.get("paths", []):
                if path_ref not in all_paths:
                    raise ConfigValidationError(
                        f"Job '{job_name}' references unknown path '{path_ref}'"
                    )

        # Validate host references in jobs
        all_hosts = set(hosts.keys())
        host_groups = data.get("host_groups", {})
        all_groups = set(host_groups.keys())

        for job_name, job_data in jobs.items():
            if "host" in job_data:
                host_ref = job_data["host"]
                if host_ref not in all_hosts:
                    raise ConfigValidationError(
                        f"Job '{job_name}' references unknown host '{host_ref}'"
                    )

            for host_ref in job_data.get("hosts", []):
                if host_ref not in all_hosts:
                    raise ConfigValidationError(
                        f"Job '{job_name}' references unknown host '{host_ref}'"
                    )

            if "host_group" in job_data:
                group_ref = job_data["host_group"]
                if group_ref not in all_groups:
                    raise ConfigValidationError(
                        f"Job '{job_name}' references unknown host_group '{group_ref}'"
                    )

            for group_ref in job_data.get("host_groups", []):
                if group_ref not in all_groups:
                    raise ConfigValidationError(
                        f"Job '{job_name}' references unknown host_group '{group_ref}'"
                    )


def load_config(config_path: Optional[str] = None) -> Config:
    """
    Convenience function to load configuration.

    Args:
        config_path: Optional explicit config file path

    Returns:
        Parsed Config object
    """
    loader = ConfigLoader(config_path)
    return loader.load()


def find_config_files() -> List[Path]:
    """Find all available config files in search paths."""
    found = []

    # Check environment variable
    env_path = os.environ.get("ROOTLIFT_CONFIG")
    if env_path:
        path = expand_path(env_path)
        if path.exists():
            found.append(path)

    # Check default paths
    for default_path in DEFAULT_CONFIG_PATHS:
        path = expand_path(default_path)
        if path.exists():
            found.append(path)

    return found
