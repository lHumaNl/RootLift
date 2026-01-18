"""Fetch command implementation."""

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional

import click

from rootlift.backends.selector import select_backend
from rootlift.config.loader import ConfigLoader
from rootlift.config.models import BackendType, ChecksumType, Config
from rootlift.credentials.resolver import Credential, CredentialResolver
from rootlift.exceptions import RootLiftError, TransferError
from rootlift.logging.handlers import get_logger
from rootlift.transfer.checksum import ChecksumValidator
from rootlift.transfer.progress import ProgressReporter
from rootlift.utils.helpers import format_bytes, format_duration


@dataclass
class FetchResult:
    """Result of a fetch operation."""

    success: bool
    exit_code: int = 0
    remote_path: str = ""
    local_path: str = ""
    bytes_transferred: int = 0
    duration: float = 0.0
    checksum: Optional[str] = None
    error: Optional[str] = None


def execute_fetch(
    config_path: Optional[Path],
    profile: Optional[str],
    host: str,
    remote_path: str,
    local_path: Optional[Path],
    user: Optional[str],
    key_path: Optional[Path],
    port: int,
    backend: BackendType,
    checksum: ChecksumType,
    timeout: int,
    retries: int,
    bandwidth_limit: int,
    dry_run: bool,
    json_output: bool,
    sudo_password: Optional[str] = None,
) -> FetchResult:
    """
    Execute a fetch operation.

    Args:
        config_path: Path to configuration file
        profile: Configuration profile
        host: Remote host
        remote_path: Remote file/directory path
        local_path: Local destination
        user: SSH username
        key_path: SSH key path
        port: SSH port
        backend: Backend type
        checksum: Checksum algorithm
        timeout: Transfer timeout
        retries: Retry count
        bandwidth_limit: Bandwidth limit KB/s
        dry_run: Dry run mode
        json_output: JSON output mode
        sudo_password: Optional sudo password for remote commands

    Returns:
        FetchResult with operation status
    """
    logger = get_logger("cli.fetch")
    start_time = datetime.now()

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

    # Determine local path
    if not local_path:
        local_path = Path.cwd() / Path(remote_path).name

    # Determine host address
    host_address = host
    if config:
        host_config = config.get_host(host)
        if host_config:
            host_address = host_config.address

    if dry_run:
        _output_dry_run(
            host=host,
            host_address=host_address,
            remote_path=remote_path,
            local_path=local_path,
            credential=credential,
            backend=backend,
            json_output=json_output,
        )
        return FetchResult(
            success=True,
            remote_path=remote_path,
            local_path=str(local_path),
        )

    # Create progress reporter
    progress = ProgressReporter(show_progress_bar=not json_output)
    progress.start_overall(1)

    job_key = f"{host}:{remote_path}"
    progress.start_transfer(
        key=job_key,
        remote_path=remote_path,
        host=host,
    )

    try:
        # Determine sudo password (from CLI or credential)
        effective_sudo_password = sudo_password or credential.sudo_password

        # Select and configure backend
        selected_backend = select_backend(
            backend_type=backend,
            host=host_address,
            port=credential.port,
            user=credential.user,
            key_path=credential.ssh_key_path,
            key_content=credential.ssh_key_content,
            key_passphrase=credential.ssh_key_passphrase,
            transfer_timeout=timeout,
            bandwidth_limit=bandwidth_limit,
            sudo_password=effective_sudo_password,
        )

        # Connect
        logger.debug(f"Connecting to {host_address}")
        selected_backend.connect()

        try:
            # Check if remote path exists
            if not selected_backend.path_exists(remote_path):
                raise TransferError(
                    f"Remote path not found: {remote_path}",
                    details={"host": host, "remote_path": remote_path},
                )

            # Ensure local directory exists
            local_path.parent.mkdir(parents=True, exist_ok=True)

            # Create progress callback
            progress_callback = progress.create_callback(job_key)

            # Perform transfer
            is_directory = selected_backend.is_directory(remote_path)
            if is_directory:
                result = selected_backend.fetch_directory(
                    remote_path=remote_path,
                    local_path=str(local_path),
                    progress_callback=progress_callback,
                )
            else:
                result = selected_backend.fetch_file(
                    remote_path=remote_path,
                    local_path=str(local_path),
                    progress_callback=progress_callback,
                )

            if not result.success:
                raise TransferError(
                    result.error or "Transfer failed",
                    details={"host": host, "remote_path": remote_path},
                )

            # Verify checksum if requested
            remote_checksum = None
            if checksum != ChecksumType.NONE and not is_directory:
                remote_checksum = selected_backend.get_remote_checksum(
                    remote_path,
                    checksum.value,
                )
                if remote_checksum:
                    validator = ChecksumValidator(checksum)
                    validator.verify(local_path, remote_checksum)

            duration = (datetime.now() - start_time).total_seconds()
            progress.complete_transfer(job_key, result.bytes_transferred)

            # Output result
            _output_success(
                host=host,
                remote_path=remote_path,
                local_path=local_path,
                bytes_transferred=result.bytes_transferred,
                duration=duration,
                checksum=remote_checksum,
                json_output=json_output,
            )

            return FetchResult(
                success=True,
                remote_path=remote_path,
                local_path=str(local_path),
                bytes_transferred=result.bytes_transferred,
                duration=duration,
                checksum=remote_checksum,
            )

        finally:
            selected_backend.disconnect()

    except RootLiftError as e:
        duration = (datetime.now() - start_time).total_seconds()
        progress.complete_transfer(job_key, 0, str(e))

        _output_error(
            host=host,
            remote_path=remote_path,
            error=str(e),
            duration=duration,
            json_output=json_output,
        )

        return FetchResult(
            success=False,
            exit_code=e.exit_code,
            remote_path=remote_path,
            local_path=str(local_path),
            duration=duration,
            error=str(e),
        )


def _resolve_credential(
    config: Optional[Config],
    host: str,
    user: Optional[str],
    key_path: Optional[Path],
    port: int,
) -> Credential:
    """Resolve credential from config and CLI args."""
    resolver = CredentialResolver()

    # Load credentials from config
    if config:
        # Get defaults
        defaults = {
            "user": config.defaults.user,
            "key": config.defaults.key,
            "port": config.defaults.port,
        }

        # Check if host has credential reference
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


def _output_dry_run(
    host: str,
    host_address: str,
    remote_path: str,
    local_path: Path,
    credential: Credential,
    backend: BackendType,
    json_output: bool,
) -> None:
    """Output dry run information."""
    if json_output:
        click.echo(json.dumps({
            "dry_run": True,
            "host": host,
            "address": host_address,
            "remote_path": remote_path,
            "local_path": str(local_path),
            "user": credential.user,
            "port": credential.port,
            "backend": backend.value,
        }, indent=2))
    else:
        click.echo("Dry run - would transfer:")
        click.echo(f"  Host:        {host} ({host_address})")
        click.echo(f"  User:        {credential.user}")
        click.echo(f"  Port:        {credential.port}")
        click.echo(f"  Remote path: {remote_path}")
        click.echo(f"  Local path:  {local_path}")
        click.echo(f"  Backend:     {backend.value}")


def _output_success(
    host: str,
    remote_path: str,
    local_path: Path,
    bytes_transferred: int,
    duration: float,
    checksum: Optional[str],
    json_output: bool,
) -> None:
    """Output successful transfer information."""
    if json_output:
        click.echo(json.dumps({
            "success": True,
            "host": host,
            "remote_path": remote_path,
            "local_path": str(local_path),
            "bytes_transferred": bytes_transferred,
            "duration_seconds": duration,
            "checksum": checksum,
        }, indent=2))
    else:
        click.echo(f"Successfully transferred {remote_path} from {host}")
        click.echo(f"  Local path: {local_path}")
        click.echo(f"  Size:       {format_bytes(bytes_transferred)}")
        click.echo(f"  Duration:   {format_duration(duration)}")
        if checksum:
            click.echo(f"  Checksum:   {checksum} (verified)")


def _output_error(
    host: str,
    remote_path: str,
    error: str,
    duration: float,
    json_output: bool,
) -> None:
    """Output error information."""
    if json_output:
        click.echo(json.dumps({
            "success": False,
            "host": host,
            "remote_path": remote_path,
            "error": error,
            "duration_seconds": duration,
        }, indent=2))
    else:
        click.echo(f"Failed to transfer {remote_path} from {host}", err=True)
        click.echo(f"  Error: {error}", err=True)
