"""Logging configuration and handlers."""

import logging
import sys
from pathlib import Path
from typing import Optional

from rootlift.config.models import LogFormat, LogLevel
from rootlift.logging.formatters import TextFormatter, JsonFormatter, CompactFormatter
from rootlift.utils.helpers import is_interactive


# Root logger name
LOGGER_NAME = "rootlift"

# Module loggers cache
_loggers: dict[str, logging.Logger] = {}


def setup_logging(
    level: LogLevel = LogLevel.INFO,
    format: LogFormat = LogFormat.TEXT,
    log_file: Optional[Path] = None,
    quiet: bool = False,
    no_color: bool = False,
) -> logging.Logger:
    """
    Configure logging for RootLift.

    Args:
        level: Logging level
        format: Output format
        log_file: Optional file to write logs
        quiet: Suppress console output
        no_color: Disable colored output

    Returns:
        Configured root logger
    """
    # Map level
    log_level = _get_log_level(level)

    # Get or create root logger
    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(log_level)

    # Remove existing handlers
    logger.handlers.clear()

    # Console handler (unless quiet)
    if not quiet:
        console_handler = logging.StreamHandler(sys.stderr)
        console_handler.setLevel(log_level)

        if format == LogFormat.JSON:
            formatter = JsonFormatter()
        else:
            use_colors = is_interactive() and not no_color
            formatter = TextFormatter(use_colors=use_colors)

        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)

    # File handler (if specified)
    if log_file:
        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setLevel(log_level)

        # Always use JSON for file logs
        file_handler.setFormatter(JsonFormatter())
        logger.addHandler(file_handler)

    return logger


def get_logger(name: str = "") -> logging.Logger:
    """
    Get a logger instance.

    Args:
        name: Logger name (will be prefixed with rootlift.)

    Returns:
        Logger instance
    """
    if name:
        full_name = f"{LOGGER_NAME}.{name}"
    else:
        full_name = LOGGER_NAME

    if full_name not in _loggers:
        _loggers[full_name] = logging.getLogger(full_name)

    return _loggers[full_name]


def _get_log_level(level: LogLevel) -> int:
    """Convert LogLevel enum to logging constant."""
    level_map = {
        LogLevel.DEBUG: logging.DEBUG,
        LogLevel.INFO: logging.INFO,
        LogLevel.WARN: logging.WARNING,
        LogLevel.WARNING: logging.WARNING,
        LogLevel.ERROR: logging.ERROR,
    }
    return level_map.get(level, logging.INFO)


class ComponentLogger:
    """Logger adapter that adds component context."""

    def __init__(self, component: str) -> None:
        """
        Initialize component logger.

        Args:
            component: Component name
        """
        self.component = component
        self._logger = get_logger(component)

    def _log(self, level: int, msg: str, **kwargs) -> None:
        """Log with component context."""
        extra = {"component": self.component}
        extra.update(kwargs)
        self._logger.log(level, msg, extra=extra)

    def debug(self, msg: str, **kwargs) -> None:
        """Log debug message."""
        self._log(logging.DEBUG, msg, **kwargs)

    def info(self, msg: str, **kwargs) -> None:
        """Log info message."""
        self._log(logging.INFO, msg, **kwargs)

    def warning(self, msg: str, **kwargs) -> None:
        """Log warning message."""
        self._log(logging.WARNING, msg, **kwargs)

    def error(self, msg: str, **kwargs) -> None:
        """Log error message."""
        self._log(logging.ERROR, msg, **kwargs)

    def exception(self, msg: str, **kwargs) -> None:
        """Log exception with traceback."""
        self._logger.exception(msg, extra={"component": self.component, **kwargs})


# Pre-defined component loggers
ssh_logger = ComponentLogger("ssh")
transfer_logger = ComponentLogger("transfer")
config_logger = ComponentLogger("config")
cli_logger = ComponentLogger("cli")
