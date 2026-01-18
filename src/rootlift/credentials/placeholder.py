"""Placeholder parsing for credential values."""

import os
import re
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from rootlift.exceptions import CredentialResolutionError
from rootlift.utils.helpers import expand_path


class PlaceholderParser:
    """
    Parse and resolve placeholder syntax in credential values.

    Supported placeholders:
    - {env:VAR_NAME} - Environment variable
    - {env:VAR_NAME|default} - Env var with default
    - {cli:arg_name} - CLI argument
    - {file:/path/to/file} - File content
    - {ask:prompt} - Interactive prompt (not implemented here)
    """

    def __init__(
        self,
        cli_args: Optional[Dict[str, str]] = None,
        allow_interactive: bool = False,
    ) -> None:
        """
        Initialize placeholder parser.

        Args:
            cli_args: CLI arguments from --arg:name=value
            allow_interactive: Whether to allow {ask:} placeholders
        """
        self.cli_args = cli_args or {}
        self.allow_interactive = allow_interactive

    def parse(self, value: str) -> str:
        """
        Parse and resolve placeholders in value.

        Args:
            value: String potentially containing placeholders

        Returns:
            Resolved string

        Raises:
            CredentialResolutionError: If required placeholder cannot be resolved
        """
        if not isinstance(value, str):
            return value

        # Find all placeholders
        pattern = r'\{([^}]+)\}'
        result = value

        for match in re.finditer(pattern, value):
            placeholder = match.group(0)
            content = match.group(1)

            resolved = self._resolve_placeholder(content)
            if resolved is not None:
                result = result.replace(placeholder, resolved, 1)

        return result

    def parse_dict(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Parse placeholders in all string values of a dict.

        Args:
            data: Dictionary to process

        Returns:
            Processed dictionary
        """
        result = {}
        for key, value in data.items():
            if isinstance(value, str):
                result[key] = self.parse(value)
            elif isinstance(value, dict):
                result[key] = self.parse_dict(value)
            elif isinstance(value, list):
                result[key] = [
                    self.parse(v) if isinstance(v, str) else v
                    for v in value
                ]
            else:
                result[key] = value
        return result

    def _resolve_placeholder(self, content: str) -> Optional[str]:
        """
        Resolve a single placeholder.

        Args:
            content: Placeholder content (without braces)

        Returns:
            Resolved value or None
        """
        # Parse placeholder type and rest
        if ":" not in content:
            return None

        placeholder_type, rest = content.split(":", 1)
        placeholder_type = placeholder_type.lower()

        # Parse modifiers
        is_required = rest.endswith("!")
        is_optional = rest.endswith("?")
        if is_required or is_optional:
            rest = rest[:-1]

        # Parse default value
        default = None
        if "|" in rest:
            rest, default = rest.split("|", 1)
            # Default might be another placeholder
            if default.startswith("{") and default.endswith("}"):
                default = self.parse(default)

        # Resolve based on type
        value = None

        if placeholder_type == "env":
            value = os.environ.get(rest)

        elif placeholder_type == "cli":
            value = self.cli_args.get(rest)
            # Handle file reference in CLI arg
            if value and value.startswith("@"):
                value = self._read_file(value[1:])

        elif placeholder_type == "file":
            value = self._read_file(rest)

        elif placeholder_type == "ask":
            if self.allow_interactive:
                value = self._interactive_prompt(rest)
            else:
                # Non-interactive mode, treat as optional
                value = None

        # Apply default if value not found
        if value is None and default is not None:
            value = default

        # Check required
        if value is None and is_required:
            raise CredentialResolutionError(
                f"Required placeholder could not be resolved: {{{content}}}",
                details={"placeholder": content, "type": placeholder_type},
            )

        # Optional returns empty string
        if value is None and is_optional:
            return ""

        return value

    def _read_file(self, path: str) -> Optional[str]:
        """Read content from file."""
        try:
            file_path = expand_path(path)
            if not file_path.exists():
                return None
            return file_path.read_text(encoding="utf-8").strip()
        except Exception:
            return None

    def _interactive_prompt(self, prompt: str) -> Optional[str]:
        """Prompt user for input."""
        import getpass

        try:
            # Check if it looks like a password prompt
            is_password = any(
                word in prompt.lower()
                for word in ["password", "passphrase", "secret", "key"]
            )

            if is_password:
                return getpass.getpass(f"{prompt}: ")
            else:
                return input(f"{prompt}: ")
        except EOFError:
            return None


def resolve_value(
    value: str,
    cli_args: Optional[Dict[str, str]] = None,
) -> str:
    """
    Convenience function to resolve placeholders in a value.

    Args:
        value: String to resolve
        cli_args: Optional CLI arguments

    Returns:
        Resolved string
    """
    parser = PlaceholderParser(cli_args=cli_args)
    return parser.parse(value)
