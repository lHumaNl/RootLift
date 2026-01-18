"""Utility helper functions."""

import os
import re
import sys
from pathlib import Path
from typing import Optional, Union


def is_windows() -> bool:
    """Check if running on Windows."""
    return sys.platform == "win32"


def is_interactive() -> bool:
    """Check if running in an interactive terminal."""
    return sys.stdout.isatty() and sys.stdin.isatty()


def expand_path(path: Union[str, Path]) -> Path:
    """Expand ~ and environment variables in path."""
    path_str = str(path)
    # Expand ~ to user home
    path_str = os.path.expanduser(path_str)
    # Expand environment variables
    path_str = os.path.expandvars(path_str)
    return Path(path_str).resolve()


def expand_env_vars(value: str) -> str:
    """
    Expand environment variables in string.

    Supports:
    - ${VAR} - direct substitution (fails if not set)
    - ${VAR:-default} - with default value
    - ${VAR:?error message} - with error message if not set
    """
    pattern = r'\$\{([^}]+)\}'

    def replace(match: re.Match) -> str:
        expr = match.group(1)

        # Check for default value syntax: VAR:-default
        if ":-" in expr:
            var_name, default = expr.split(":-", 1)
            return os.environ.get(var_name, default)

        # Check for error syntax: VAR:?error
        if ":?" in expr:
            var_name, error_msg = expr.split(":?", 1)
            value = os.environ.get(var_name)
            if value is None:
                raise ValueError(f"Environment variable {var_name} not set: {error_msg}")
            return value

        # Direct substitution
        value = os.environ.get(expr)
        if value is None:
            raise ValueError(f"Environment variable {expr} not set")
        return value

    return re.sub(pattern, replace, value)


def format_bytes(size: int) -> str:
    """Format bytes as human-readable string."""
    if size < 0:
        return "0 B"

    units = ["B", "KB", "MB", "GB", "TB", "PB"]
    unit_index = 0
    size_float = float(size)

    while size_float >= 1024 and unit_index < len(units) - 1:
        size_float /= 1024
        unit_index += 1

    if unit_index == 0:
        return f"{int(size_float)} {units[unit_index]}"
    return f"{size_float:.1f} {units[unit_index]}"


def format_duration(seconds: float) -> str:
    """Format duration as human-readable string."""
    if seconds < 0:
        seconds = 0

    if seconds < 1:
        return f"{int(seconds * 1000)}ms"

    if seconds < 60:
        return f"{seconds:.1f}s"

    minutes = int(seconds // 60)
    secs = int(seconds % 60)

    if minutes < 60:
        return f"{minutes}m {secs}s"

    hours = minutes // 60
    mins = minutes % 60
    return f"{hours}h {mins}m {secs}s"


def parse_size(size_str: str) -> int:
    """
    Parse size string to bytes.

    Examples:
        "100" -> 100
        "1KB" -> 1024
        "1.5MB" -> 1572864
        "1GB" -> 1073741824
    """
    size_str = size_str.strip().upper()

    units = {
        "B": 1,
        "KB": 1024,
        "K": 1024,
        "MB": 1024 ** 2,
        "M": 1024 ** 2,
        "GB": 1024 ** 3,
        "G": 1024 ** 3,
        "TB": 1024 ** 4,
        "T": 1024 ** 4,
    }

    # Try to extract number and unit
    match = re.match(r'^([\d.]+)\s*([A-Z]*)$', size_str)
    if not match:
        raise ValueError(f"Invalid size format: {size_str}")

    number = float(match.group(1))
    unit = match.group(2) or "B"

    if unit not in units:
        raise ValueError(f"Unknown size unit: {unit}")

    return int(number * units[unit])


def parse_duration(duration_str: str) -> float:
    """
    Parse duration string to seconds.

    Examples:
        "30" -> 30
        "30s" -> 30
        "5m" -> 300
        "1h" -> 3600
        "1h30m" -> 5400
    """
    duration_str = duration_str.strip().lower()

    # If just a number, treat as seconds
    if duration_str.isdigit():
        return float(duration_str)

    total_seconds = 0.0
    pattern = r'(\d+(?:\.\d+)?)\s*([smhd])'

    units = {
        "s": 1,
        "m": 60,
        "h": 3600,
        "d": 86400,
    }

    matches = re.findall(pattern, duration_str)
    if not matches:
        raise ValueError(f"Invalid duration format: {duration_str}")

    for value, unit in matches:
        total_seconds += float(value) * units[unit]

    return total_seconds


def ensure_dir(path: Union[str, Path]) -> Path:
    """Ensure directory exists, create if necessary."""
    path = Path(path)
    if path.suffix:  # Has extension, probably a file
        path = path.parent
    path.mkdir(parents=True, exist_ok=True)
    return path


def sanitize_filename(filename: str) -> str:
    """Sanitize filename by removing/replacing invalid characters."""
    # Replace invalid characters
    invalid_chars = '<>:"/\\|?*'
    for char in invalid_chars:
        filename = filename.replace(char, "_")

    # Remove control characters
    filename = "".join(c for c in filename if ord(c) >= 32)

    # Limit length
    if len(filename) > 255:
        name, ext = os.path.splitext(filename)
        filename = name[:255 - len(ext)] + ext

    return filename or "unnamed"


def get_file_mode(path: Path) -> Optional[int]:
    """Get file permissions mode."""
    try:
        return path.stat().st_mode & 0o777
    except OSError:
        return None


def set_file_mode(path: Path, mode: int) -> bool:
    """Set file permissions mode."""
    try:
        path.chmod(mode)
        return True
    except OSError:
        return False


def normalize_remote_path(path: str) -> str:
    """Normalize remote path (Unix-style)."""
    # Ensure forward slashes
    path = path.replace("\\", "/")
    # Remove trailing slash unless root
    if path != "/" and path.endswith("/"):
        path = path.rstrip("/")
    return path


def is_absolute_path(path: str) -> bool:
    """Check if path is absolute (Unix or Windows)."""
    # Unix absolute
    if path.startswith("/"):
        return True
    # Windows absolute (C:\ or \\)
    if len(path) >= 2 and path[1] == ":":
        return True
    if path.startswith("\\\\"):
        return True
    return False


def join_remote_path(*parts: str) -> str:
    """Join path parts with forward slashes (Unix-style)."""
    result = "/".join(p.strip("/") for p in parts if p)
    if parts and parts[0].startswith("/"):
        result = "/" + result
    return result


def get_temp_dir() -> Path:
    """Get system temp directory."""
    import tempfile
    return Path(tempfile.gettempdir())


def generate_temp_filename(prefix: str = "rootlift_", suffix: str = "") -> Path:
    """Generate a unique temporary filename."""
    import tempfile
    fd, path = tempfile.mkstemp(prefix=prefix, suffix=suffix)
    os.close(fd)
    return Path(path)
