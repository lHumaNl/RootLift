"""Log formatters for different output formats."""

import json
import logging
from datetime import datetime
from typing import Any, Dict


class TextFormatter(logging.Formatter):
    """Human-readable text log formatter."""

    COLORS = {
        "DEBUG": "\033[36m",     # Cyan
        "INFO": "\033[32m",      # Green
        "WARNING": "\033[33m",   # Yellow
        "ERROR": "\033[31m",     # Red
        "CRITICAL": "\033[35m",  # Magenta
    }
    RESET = "\033[0m"

    def __init__(self, use_colors: bool = True) -> None:
        """
        Initialize formatter.

        Args:
            use_colors: Whether to use ANSI colors
        """
        super().__init__()
        self.use_colors = use_colors

    def format(self, record: logging.LogRecord) -> str:
        """Format log record."""
        timestamp = datetime.fromtimestamp(record.created).strftime("%Y-%m-%d %H:%M:%S")
        level = record.levelname

        # Get component from record extras
        component = getattr(record, "component", record.name.split(".")[-1])

        # Build message
        message = record.getMessage()

        # Add extra context
        extras = self._get_extras(record)
        if extras:
            extra_str = " ".join(f"{k}={v}" for k, v in extras.items())
            message = f"{message} [{extra_str}]"

        # Apply colors
        if self.use_colors:
            color = self.COLORS.get(level, "")
            level_str = f"{color}{level:5s}{self.RESET}"
        else:
            level_str = f"{level:5s}"

        return f"{timestamp} {level_str} [{component}] {message}"

    def _get_extras(self, record: logging.LogRecord) -> Dict[str, Any]:
        """Extract extra fields from log record."""
        standard_attrs = {
            "name", "msg", "args", "created", "filename", "funcName",
            "levelname", "levelno", "lineno", "module", "msecs",
            "pathname", "process", "processName", "relativeCreated",
            "stack_info", "exc_info", "exc_text", "thread", "threadName",
            "taskName", "message", "component",
        }

        extras = {}
        for key, value in record.__dict__.items():
            if key not in standard_attrs and not key.startswith("_"):
                extras[key] = value

        return extras


class JsonFormatter(logging.Formatter):
    """JSON log formatter (NDJSON - newline delimited JSON)."""

    def format(self, record: logging.LogRecord) -> str:
        """Format log record as JSON."""
        log_data = {
            "ts": datetime.fromtimestamp(record.created).isoformat() + "Z",
            "level": record.levelname,
            "component": getattr(record, "component", record.name.split(".")[-1]),
            "msg": record.getMessage(),
        }

        # Add extra fields
        extras = self._get_extras(record)
        log_data.update(extras)

        # Add exception info if present
        if record.exc_info:
            log_data["exception"] = self.formatException(record.exc_info)

        return json.dumps(log_data, default=str)

    def _get_extras(self, record: logging.LogRecord) -> Dict[str, Any]:
        """Extract extra fields from log record."""
        standard_attrs = {
            "name", "msg", "args", "created", "filename", "funcName",
            "levelname", "levelno", "lineno", "module", "msecs",
            "pathname", "process", "processName", "relativeCreated",
            "stack_info", "exc_info", "exc_text", "thread", "threadName",
            "taskName", "message", "component",
        }

        extras = {}
        for key, value in record.__dict__.items():
            if key not in standard_attrs and not key.startswith("_"):
                # Ensure value is JSON serializable
                try:
                    json.dumps(value)
                    extras[key] = value
                except (TypeError, ValueError):
                    extras[key] = str(value)

        return extras


class CompactFormatter(logging.Formatter):
    """Compact single-line formatter for CI/CD logs."""

    def format(self, record: logging.LogRecord) -> str:
        """Format log record compactly."""
        timestamp = datetime.fromtimestamp(record.created).strftime("%H:%M:%S")
        level = record.levelname[0]  # Just first letter
        component = getattr(record, "component", "")

        message = record.getMessage()

        if component:
            return f"[{timestamp}] {level} {component}: {message}"
        return f"[{timestamp}] {level} {message}"
