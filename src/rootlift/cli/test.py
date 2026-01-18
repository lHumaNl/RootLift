"""Test command implementation."""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import click

from rootlift.config.loader import ConfigLoader
from rootlift.config.models import Config
from rootlift.credentials.resolver import Credential, CredentialResolver
from rootlift.exceptions import AuthenticationError, ConnectionError, RootLiftError
from rootlift.logging.handlers import get_logger
from rootlift.ssh.connection import SSHConnection


@dataclass
class TestResult:
    """Result of a test operation."""

    success: bool
    exit_code: int = 0
    host: str = ""
    connection_ok: bool = False
    sudo_ok: Optional[bool] = None
    path_ok: Optional[bool] = None
    error: Optional[str] = None


def execute_test(
    config_path: Optional[Path],
    profile: Optional[str],
    host: str,
    user: Optional[str],
    key_path: Optional[Path],
    port: int,
    test_sudo: bool,
    test_path: Optional[str],
    json_output: bool,
) -> TestResult:
    """
    Execute a connection test.

    Args:
        config_path: Path to configuration file
        profile: Configuration profile
        host: Remote host
        user: SSH username
        key_path: SSH key path
        port: SSH port
        test_sudo: Test sudo access
        test_path: Path to test access
        json_output: JSON output mode

    Returns:
        TestResult with test status
    """
    logger = get_logger("cli.test")

    # Load config if provided
    config: Optional[Config] = None
    if config_path:
        loader = ConfigLoader()
        config = loader.load(config_path)
        if profile:
            config = loader.apply_profile(config, profile)

    # Resolve credential
    credential = _resolve_credential(
        config=config,
        host=host,
        user=user,
        key_path=key_path,
        port=port,
    )

    # Determine host address
    host_address = host
    if config:
        host_config = config.get_host(host)
        if host_config:
            host_address = host_config.address

    result = TestResult(
        success=True,
        host=host,
    )

    if not json_output:
        click.echo(f"Testing connection to {host} ({host_address})")
        click.echo(f"  User: {credential.user}")
        click.echo(f"  Port: {credential.port}")
        if credential.ssh_key_path:
            click.echo(f"  Key:  {credential.ssh_key_path}")
        click.echo("")

    # Test SSH connection
    connection = SSHConnection(
        host=host_address,
        port=credential.port,
        user=credential.user,
        key_path=credential.ssh_key_path,
        key_content=credential.ssh_key_content,
        key_passphrase=credential.ssh_key_passphrase,
    )

    try:
        # Test basic connection
        if not json_output:
            click.echo("Testing SSH connection... ", nl=False)

        connection.connect()
        result.connection_ok = True

        if not json_output:
            click.echo("OK")

        # Test basic command execution
        if not json_output:
            click.echo("Testing command execution... ", nl=False)

        exit_code, stdout, _ = connection.exec_command("echo 'test'")
        if exit_code == 0:
            if not json_output:
                click.echo("OK")
        else:
            if not json_output:
                click.echo("FAILED")
            result.success = False

        # Test sudo access if requested
        if test_sudo:
            if not json_output:
                click.echo("Testing sudo access... ", nl=False)

            exit_code, stdout, stderr = connection.exec_command(
                "sudo -n true 2>/dev/null || echo 'NEED_PASSWORD'"
            )

            if exit_code == 0 and "NEED_PASSWORD" not in stdout:
                result.sudo_ok = True
                if not json_output:
                    click.echo("OK (passwordless)")
            else:
                # Try with TTY (may prompt for password)
                exit_code, stdout, stderr = connection.exec_command(
                    "sudo true",
                    timeout=10,
                )
                if exit_code == 0:
                    result.sudo_ok = True
                    if not json_output:
                        click.echo("OK (with authentication)")
                else:
                    result.sudo_ok = False
                    if not json_output:
                        click.echo("FAILED")
                    result.success = False

        # Test path access if requested
        if test_path:
            if not json_output:
                click.echo(f"Testing access to {test_path}... ", nl=False)

            # First check if path exists
            exit_code, stdout, _ = connection.exec_command(
                f"sudo test -e '{test_path}' && echo EXISTS"
            )

            if exit_code == 0 and "EXISTS" in stdout:
                # Check if readable
                exit_code, stdout, _ = connection.exec_command(
                    f"sudo test -r '{test_path}' && echo READABLE"
                )
                if exit_code == 0 and "READABLE" in stdout:
                    result.path_ok = True
                    if not json_output:
                        click.echo("OK")
                else:
                    result.path_ok = False
                    if not json_output:
                        click.echo("EXISTS but not readable")
            else:
                result.path_ok = False
                if not json_output:
                    click.echo("NOT FOUND")
                result.success = False

    except ConnectionError as e:
        result.connection_ok = False
        result.success = False
        result.exit_code = e.exit_code
        result.error = str(e)
        if not json_output:
            click.echo("FAILED")
            click.echo(f"  Error: {e}", err=True)

    except AuthenticationError as e:
        result.connection_ok = False
        result.success = False
        result.exit_code = e.exit_code
        result.error = str(e)
        if not json_output:
            click.echo("FAILED")
            click.echo(f"  Error: {e}", err=True)

    except RootLiftError as e:
        result.success = False
        result.exit_code = e.exit_code
        result.error = str(e)
        if not json_output:
            click.echo(f"Error: {e}", err=True)

    finally:
        connection.disconnect()

    # Output JSON result
    if json_output:
        output = {
            "success": result.success,
            "host": result.host,
            "address": host_address,
            "user": credential.user,
            "port": credential.port,
            "tests": {
                "connection": result.connection_ok,
            },
        }
        if test_sudo:
            output["tests"]["sudo"] = result.sudo_ok
        if test_path:
            output["tests"]["path_access"] = result.path_ok
            output["tested_path"] = test_path
        if result.error:
            output["error"] = result.error

        click.echo(json.dumps(output, indent=2))
    else:
        # Output summary
        click.echo("")
        if result.success:
            click.echo("All tests passed.")
        else:
            click.echo("Some tests failed.")

    return result


def _resolve_credential(
    config: Optional[Config],
    host: str,
    user: Optional[str],
    key_path: Optional[Path],
    port: int,
) -> Credential:
    """Resolve credential from config and CLI args."""
    resolver = CredentialResolver()

    if config:
        defaults = {
            "user": config.defaults.user,
            "key": config.defaults.key,
            "port": config.defaults.port,
        }

        host_config = config.get_host(host)
        if host_config:
            credential = resolver.resolve_for_host(
                {"credential": host_config.credential},
                defaults=defaults,
            )
        else:
            credential = Credential(
                user=defaults.get("user", ""),
                ssh_key_path=defaults.get("key"),
                port=defaults.get("port", 22),
            )
    else:
        credential = Credential(port=port)

    # Apply CLI overrides
    if user:
        credential.user = user
    if key_path:
        credential.ssh_key_path = str(key_path)
    if port != 22:
        credential.port = port

    # Fall back to current user
    if not credential.user:
        import os
        credential.user = os.environ.get("USER", os.environ.get("USERNAME", ""))

    return credential
