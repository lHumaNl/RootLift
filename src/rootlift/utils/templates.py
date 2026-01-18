"""Template rendering for paths and strings."""

import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, Optional


@dataclass
class TemplateContext:
    """Context for template rendering."""

    host: str = ""
    address: str = ""
    user: str = ""
    job_name: str = ""
    path_name: str = ""
    remote_name: str = ""
    remote_dir: str = ""
    profile: str = ""

    # Auto-populated
    date: str = field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d"))
    time: str = field(default_factory=lambda: datetime.now().strftime("%H-%M-%S"))
    datetime: str = field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d_%H-%M-%S"))
    timestamp: str = field(default_factory=lambda: str(int(datetime.now().timestamp())))

    # Custom variables
    extra: Dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, str]:
        """Convert to dictionary for template rendering."""
        result = {
            "host": self.host,
            "address": self.address,
            "user": self.user,
            "job_name": self.job_name,
            "path_name": self.path_name,
            "remote_name": self.remote_name,
            "remote_dir": self.remote_dir,
            "profile": self.profile,
            "date": self.date,
            "time": self.time,
            "datetime": self.datetime,
            "timestamp": self.timestamp,
        }
        result.update(self.extra)
        return result


def render_template(template: str, context: Optional[TemplateContext] = None, **kwargs: Any) -> str:
    """
    Render template string with context variables.

    Supports:
    - {var} - simple variable substitution
    - {env:VAR} - environment variable
    - {env:VAR|default} - env var with default

    Args:
        template: Template string with {placeholders}
        context: TemplateContext object
        **kwargs: Additional variables to include

    Returns:
        Rendered string
    """
    import os

    if context is None:
        context = TemplateContext()

    # Build variables dict
    variables = context.to_dict()
    variables.update(kwargs)

    def replace_var(match: re.Match) -> str:
        expr = match.group(1)

        # Environment variable: {env:VAR} or {env:VAR|default}
        if expr.startswith("env:"):
            env_expr = expr[4:]
            if "|" in env_expr:
                var_name, default = env_expr.split("|", 1)
                return os.environ.get(var_name, default)
            return os.environ.get(env_expr, "")

        # Regular variable with optional default
        if "|" in expr:
            var_name, default = expr.split("|", 1)
            return str(variables.get(var_name, default))

        # Simple variable lookup
        return str(variables.get(expr, f"{{{expr}}}"))

    # Replace {var} patterns
    pattern = r'\{([^}]+)\}'
    return re.sub(pattern, replace_var, template)


def validate_template(template: str) -> list[str]:
    """
    Validate template and return list of required variables.

    Args:
        template: Template string

    Returns:
        List of variable names used in template
    """
    pattern = r'\{([^}|]+)(?:\|[^}]*)?\}'
    matches = re.findall(pattern, template)

    variables = []
    for match in matches:
        # Skip env: variables
        if not match.startswith("env:"):
            variables.append(match)

    return variables


def extract_template_vars(template: str) -> Dict[str, Optional[str]]:
    """
    Extract all template variables with their defaults.

    Args:
        template: Template string

    Returns:
        Dict of variable names to default values (None if no default)
    """
    pattern = r'\{([^}]+)\}'
    matches = re.findall(pattern, template)

    result: Dict[str, Optional[str]] = {}
    for match in matches:
        if match.startswith("env:"):
            continue

        if "|" in match:
            var_name, default = match.split("|", 1)
            result[var_name] = default
        else:
            result[match] = None

    return result
