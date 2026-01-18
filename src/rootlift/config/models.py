"""Configuration data models."""

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Union


class BackendType(str, Enum):
    """Available transfer backends."""

    AUTO = "auto"
    PARAMIKO = "paramiko"
    RSYNC = "rsync"


class ChecksumType(str, Enum):
    """Supported checksum algorithms."""

    NONE = "none"
    MD5 = "md5"
    SHA256 = "sha256"
    SHA512 = "sha512"


class HostKeyCheckMode(str, Enum):
    """Host key verification modes."""

    STRICT = "strict"
    WARN = "warn"
    DISABLE = "disable"


class LogLevel(str, Enum):
    """Logging levels."""

    DEBUG = "debug"
    INFO = "info"
    WARN = "warn"
    WARNING = "warning"
    ERROR = "error"


class LogFormat(str, Enum):
    """Log output formats."""

    TEXT = "text"
    JSON = "json"


class RetryBackoff(str, Enum):
    """Retry backoff strategies."""

    NONE = "none"
    LINEAR = "linear"
    EXPONENTIAL = "exponential"


class PathType(str, Enum):
    """Path types for downloads."""

    FILE = "file"
    DIRECTORY = "directory"
    BUNDLE = "bundle"


class SelectorType(str, Enum):
    """Dynamic path selector types."""

    LATEST = "latest"
    OLDEST = "oldest"
    NEWEST_BY_NAME = "newest_by_name"
    OLDEST_BY_NAME = "oldest_by_name"
    LARGEST = "largest"
    SMALLEST = "smallest"
    NTH = "nth"
    ALL_MATCHING = "all_matching"
    TODAY = "today"
    YESTERDAY = "yesterday"
    DAYS_AGO = "days_ago"


class IfExistsAction(str, Enum):
    """Action when local file exists."""

    OVERWRITE = "overwrite"
    SKIP = "skip"
    CHECKSUM = "checksum"
    NEWER = "newer"
    BACKUP = "backup"


class SudoMode(str, Enum):
    """Sudo usage modes."""

    OFF = "false"      # Never use sudo
    ON = "true"        # Always use sudo
    AUTO = "auto"      # Try without sudo first, then with sudo

    @classmethod
    def parse(cls, value: Any, default: str = "auto") -> "SudoMode":
        """Parse sudo value from YAML (handles bool and string)."""
        if value is None:
            return cls(default)
        if isinstance(value, bool):
            return cls.ON if value else cls.OFF
        return cls(str(value))


@dataclass
class Defaults:
    """Default settings for all operations."""

    # SSH Connection
    user: str = ""
    port: int = 22
    key: str = ""

    # Timeouts (seconds)
    connect_timeout: int = 30
    command_timeout: int = 60
    transfer_timeout: int = 300

    # Retry settings
    retries: int = 3
    retry_delay: int = 5
    retry_backoff: RetryBackoff = RetryBackoff.EXPONENTIAL
    retry_max_delay: int = 300

    # Transfer settings
    bandwidth_limit: int = 0  # KB/s, 0 = unlimited
    checksum: ChecksumType = ChecksumType.NONE
    preserve: bool = True

    # Security
    host_key_check: HostKeyCheckMode = HostKeyCheckMode.STRICT
    sudo: SudoMode = SudoMode.AUTO  # Whether to use sudo for remote commands

    # Backend
    backend: BackendType = BackendType.AUTO

    # Logging
    log_level: LogLevel = LogLevel.INFO
    log_format: LogFormat = LogFormat.TEXT

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Defaults":
        """Create Defaults from dictionary."""
        return cls(
            user=data.get("user", ""),
            port=data.get("port", 22),
            key=data.get("key", ""),
            connect_timeout=data.get("connect_timeout", 30),
            command_timeout=data.get("command_timeout", 60),
            transfer_timeout=data.get("transfer_timeout", 300),
            retries=data.get("retries", 3),
            retry_delay=data.get("retry_delay", 5),
            retry_backoff=RetryBackoff(data.get("retry_backoff", "exponential")),
            retry_max_delay=data.get("retry_max_delay", 300),
            bandwidth_limit=data.get("bandwidth_limit", 0),
            checksum=ChecksumType(data.get("checksum", "none")),
            preserve=data.get("preserve", True),
            host_key_check=HostKeyCheckMode(data.get("host_key_check", "strict")),
            sudo=SudoMode.parse(data.get("sudo")),
            backend=BackendType(data.get("backend", "auto")),
            log_level=LogLevel(data.get("log_level", "info")),
            log_format=LogFormat(data.get("log_format", "text")),
        )


@dataclass
class HostConfig:
    """Configuration for a remote host."""

    name: str
    address: str
    user: Optional[str] = None
    port: Optional[int] = None
    key: Optional[str] = None
    connect_timeout: Optional[int] = None
    credential: Optional[str] = None
    credential_override: Optional[Dict[str, Any]] = None

    @classmethod
    def from_dict(cls, name: str, data: Dict[str, Any]) -> "HostConfig":
        """Create HostConfig from dictionary."""
        return cls(
            name=name,
            address=data.get("address", ""),
            user=data.get("user"),
            port=data.get("port"),
            key=data.get("key"),
            connect_timeout=data.get("connect_timeout"),
            credential=data.get("credential"),
            credential_override=data.get("credential_override"),
        )


@dataclass
class StaticPathConfig:
    """Configuration for a static path."""

    name: str
    type: PathType
    remote: str = ""
    files: List[str] = field(default_factory=list)  # For bundle type
    local_name: Optional[str] = None
    description: str = ""
    exclude: List[str] = field(default_factory=list)
    sudo: Optional[SudoMode] = None  # Override sudo setting for this path

    @classmethod
    def from_dict(cls, name: str, data: Dict[str, Any]) -> "StaticPathConfig":
        """Create StaticPathConfig from dictionary."""
        sudo_value = data.get("sudo")
        return cls(
            name=name,
            type=PathType(data.get("type", "file")),
            remote=data.get("remote", ""),
            files=data.get("files", []),
            local_name=data.get("local_name"),
            description=data.get("description", ""),
            exclude=data.get("exclude", []),
            sudo=SudoMode.parse(sudo_value) if sudo_value is not None else None,
        )


@dataclass
class DynamicPathConfig:
    """Configuration for a dynamic path with selector."""

    name: str
    type: PathType
    base_path: str
    selector: SelectorType
    pattern: str = "*"
    description: str = ""

    # For nth selector
    sort_by: str = "mtime"
    sort_order: str = "desc"
    index: int = 0

    # For all_matching selector
    limit: Optional[int] = None

    # For days_ago selector
    days: int = 0

    # Sudo override
    sudo: Optional[SudoMode] = None

    @classmethod
    def from_dict(cls, name: str, data: Dict[str, Any]) -> "DynamicPathConfig":
        """Create DynamicPathConfig from dictionary."""
        sudo_value = data.get("sudo")
        return cls(
            name=name,
            type=PathType(data.get("type", "file")),
            base_path=data.get("base_path", ""),
            selector=SelectorType(data.get("selector", "latest")),
            pattern=data.get("pattern", "*"),
            description=data.get("description", ""),
            sort_by=data.get("sort_by", "mtime"),
            sort_order=data.get("sort_order", "desc"),
            index=data.get("index", 0),
            limit=data.get("limit"),
            days=data.get("days", 0),
            sudo=SudoMode.parse(sudo_value) if sudo_value is not None else None,
        )


PathConfig = Union[StaticPathConfig, DynamicPathConfig]


@dataclass
class InlinePathConfig:
    """Inline path definition within a job."""

    type: PathType
    remote: Optional[str] = None
    base_path: Optional[str] = None
    selector: Optional[SelectorType] = None
    pattern: str = "*"

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "InlinePathConfig":
        """Create InlinePathConfig from dictionary."""
        selector = data.get("selector")
        return cls(
            type=PathType(data.get("type", "file")),
            remote=data.get("remote"),
            base_path=data.get("base_path"),
            selector=SelectorType(selector) if selector else None,
            pattern=data.get("pattern", "*"),
        )


@dataclass
class JobConditions:
    """Conditions for job execution."""

    min_size: Optional[str] = None  # e.g., "1MB"
    max_age: Optional[str] = None  # e.g., "24h"
    must_exist: bool = True

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "JobConditions":
        """Create JobConditions from dictionary."""
        return cls(
            min_size=data.get("min_size"),
            max_age=data.get("max_age"),
            must_exist=data.get("must_exist", True),
        )


@dataclass
class JobConfig:
    """Configuration for a download job."""

    name: str
    description: str = ""

    # Host specification (one of these)
    host: Optional[str] = None
    hosts: List[str] = field(default_factory=list)
    host_group: Optional[str] = None
    host_groups: List[str] = field(default_factory=list)

    # Path specification (one of these)
    path: Optional[str] = None
    paths: List[str] = field(default_factory=list)
    inline_path: Optional[InlinePathConfig] = None

    # Destination
    local_path: str = "./"

    # Overrides
    timeout: Optional[int] = None
    retries: Optional[int] = None
    bandwidth_limit: Optional[int] = None
    checksum: Optional[ChecksumType] = None
    sudo: Optional[SudoMode] = None  # Override sudo setting for this job

    # Conditions
    conditions: Optional[JobConditions] = None

    # Parallelism
    parallel_hosts: int = 1

    # Credential override
    credential_override: Optional[Dict[str, Any]] = None

    # Actions
    on_success: List[Dict[str, Any]] = field(default_factory=list)
    on_error: List[Dict[str, Any]] = field(default_factory=list)

    @classmethod
    def from_dict(cls, name: str, data: Dict[str, Any]) -> "JobConfig":
        """Create JobConfig from dictionary."""
        conditions_data = data.get("conditions")
        inline_path_data = data.get("inline_path")
        sudo_value = data.get("sudo")

        return cls(
            name=name,
            description=data.get("description", ""),
            host=data.get("host"),
            hosts=data.get("hosts", []),
            host_group=data.get("host_group"),
            host_groups=data.get("host_groups", []),
            path=data.get("path"),
            paths=data.get("paths", []),
            inline_path=InlinePathConfig.from_dict(inline_path_data) if inline_path_data else None,
            local_path=data.get("local_path", "./"),
            timeout=data.get("timeout"),
            retries=data.get("retries"),
            bandwidth_limit=data.get("bandwidth_limit"),
            checksum=ChecksumType(data["checksum"]) if data.get("checksum") else None,
            sudo=SudoMode.parse(sudo_value) if sudo_value is not None else None,
            conditions=JobConditions.from_dict(conditions_data) if conditions_data else None,
            parallel_hosts=data.get("parallel_hosts", 1),
            credential_override=data.get("credential_override"),
            on_success=data.get("on_success", []),
            on_error=data.get("on_error", []),
        )


@dataclass
class HostGroupConfig:
    """Configuration for a group of hosts."""

    name: str
    credential: Optional[str] = None
    credential_override: Optional[Dict[str, Any]] = None
    hosts: List[Dict[str, Any]] = field(default_factory=list)

    @classmethod
    def from_dict(cls, name: str, data: Dict[str, Any]) -> "HostGroupConfig":
        """Create HostGroupConfig from dictionary."""
        return cls(
            name=name,
            credential=data.get("credential"),
            credential_override=data.get("credential_override"),
            hosts=data.get("hosts", []),
        )


@dataclass
class NotificationConfig:
    """Configuration for webhook notifications."""

    url: str
    method: str = "POST"
    headers: Dict[str, str] = field(default_factory=dict)
    body: str = ""
    timeout: int = 10

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "NotificationConfig":
        """Create NotificationConfig from dictionary."""
        return cls(
            url=data.get("url", ""),
            method=data.get("method", "POST"),
            headers=data.get("headers", {}),
            body=data.get("body", ""),
            timeout=data.get("timeout", 10),
        )


@dataclass
class ProfileConfig:
    """Configuration for an environment profile."""

    name: str
    defaults: Optional[Dict[str, Any]] = None
    hosts: Optional[Dict[str, Dict[str, Any]]] = None

    @classmethod
    def from_dict(cls, name: str, data: Dict[str, Any]) -> "ProfileConfig":
        """Create ProfileConfig from dictionary."""
        return cls(
            name=name,
            defaults=data.get("defaults"),
            hosts=data.get("hosts"),
        )


@dataclass
class Config:
    """Complete RootLift configuration."""

    version: str = "1"
    defaults: Defaults = field(default_factory=Defaults)
    hosts: Dict[str, HostConfig] = field(default_factory=dict)
    host_groups: Dict[str, HostGroupConfig] = field(default_factory=dict)
    paths_static: Dict[str, StaticPathConfig] = field(default_factory=dict)
    paths_dynamic: Dict[str, DynamicPathConfig] = field(default_factory=dict)
    jobs: Dict[str, JobConfig] = field(default_factory=dict)
    profiles: Dict[str, ProfileConfig] = field(default_factory=dict)
    notifications: Dict[str, NotificationConfig] = field(default_factory=dict)
    credential_sources: List[Dict[str, Any]] = field(default_factory=list)
    _credentials: Dict[str, Dict[str, Any]] = field(default_factory=dict)

    # Source file path
    source_path: Optional[Path] = None

    @property
    def paths(self) -> Dict[str, PathConfig]:
        """Get all paths (static and dynamic combined)."""
        result: Dict[str, PathConfig] = {}
        result.update(self.paths_static)
        result.update(self.paths_dynamic)
        return result

    @property
    def credentials(self) -> Dict[str, Dict[str, Any]]:
        """Get credentials from config."""
        return self._credentials

    def get_host(self, name: str) -> Optional[HostConfig]:
        """Get host configuration by name."""
        return self.hosts.get(name)

    def get_path(self, name: str) -> Optional[PathConfig]:
        """Get path configuration by name (static or dynamic)."""
        if name in self.paths_static:
            return self.paths_static[name]
        return self.paths_dynamic.get(name)

    def get_job(self, name: str) -> Optional[JobConfig]:
        """Get job configuration by name."""
        return self.jobs.get(name)

    def get_profile(self, name: str) -> Optional[ProfileConfig]:
        """Get profile configuration by name."""
        return self.profiles.get(name)

    @classmethod
    def from_dict(cls, data: Dict[str, Any], source_path: Optional[Path] = None) -> "Config":
        """Create Config from dictionary."""
        # Parse defaults
        defaults_data = data.get("defaults", {})
        defaults = Defaults.from_dict(defaults_data)

        # Parse hosts
        hosts = {}
        for name, host_data in data.get("hosts", {}).items():
            hosts[name] = HostConfig.from_dict(name, host_data)

        # Parse host groups
        host_groups = {}
        for name, group_data in data.get("host_groups", {}).items():
            host_groups[name] = HostGroupConfig.from_dict(name, group_data)

        # Parse paths
        # Support both flat format (paths.name) and nested format (paths.static.name)
        paths_data = data.get("paths", {})
        paths_static = {}
        paths_dynamic = {}

        if "static" in paths_data or "dynamic" in paths_data:
            # Nested format
            for name, path_data in paths_data.get("static", {}).items():
                paths_static[name] = StaticPathConfig.from_dict(name, path_data)

            for name, path_data in paths_data.get("dynamic", {}).items():
                paths_dynamic[name] = DynamicPathConfig.from_dict(name, path_data)
        else:
            # Flat format - determine type by presence of selector/pattern
            for name, path_data in paths_data.items():
                if not isinstance(path_data, dict):
                    continue
                if "selector" in path_data or "pattern" in path_data or "base_path" in path_data:
                    paths_dynamic[name] = DynamicPathConfig.from_dict(name, path_data)
                else:
                    paths_static[name] = StaticPathConfig.from_dict(name, path_data)

        # Parse jobs
        jobs = {}
        for name, job_data in data.get("jobs", {}).items():
            jobs[name] = JobConfig.from_dict(name, job_data)

        # Parse profiles
        profiles = {}
        for name, profile_data in data.get("profiles", {}).items():
            profiles[name] = ProfileConfig.from_dict(name, profile_data)

        # Parse notifications
        notifications = {}
        for event_type in ["on_success", "on_error", "on_complete"]:
            if event_type in data.get("notifications", {}):
                notifications[event_type] = NotificationConfig.from_dict(
                    data["notifications"][event_type]
                )

        # Parse credentials
        credentials = data.get("credentials", {})

        return cls(
            version=data.get("version", "1"),
            defaults=defaults,
            hosts=hosts,
            host_groups=host_groups,
            paths_static=paths_static,
            paths_dynamic=paths_dynamic,
            jobs=jobs,
            profiles=profiles,
            notifications=notifications,
            credential_sources=data.get("credential_sources", []),
            _credentials=credentials,
            source_path=source_path,
        )
