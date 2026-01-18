"""RootLift CLI - Main entry point."""

import sys
from pathlib import Path
from typing import Optional

import click

from rootlift import __version__
from rootlift.config.loader import ConfigLoader
from rootlift.config.models import BackendType, ChecksumType, LogLevel
from rootlift.exceptions import RootLiftError
from rootlift.logging.handlers import setup_logging, get_logger


# Common options decorator
def common_options(f):
    """Add common options to a command."""
    f = click.option(
        "--config", "-c",
        type=click.Path(exists=True, path_type=Path),
        help="Path to configuration file",
    )(f)
    f = click.option(
        "--profile", "-p",
        help="Configuration profile to use",
    )(f)
    f = click.option(
        "--log-level", "-l",
        type=click.Choice(["debug", "info", "warn", "error"], case_sensitive=False),
        default="info",
        help="Logging level",
    )(f)
    f = click.option(
        "--quiet", "-q",
        is_flag=True,
        help="Suppress non-error output",
    )(f)
    f = click.option(
        "--no-color",
        is_flag=True,
        help="Disable colored output",
    )(f)
    f = click.option(
        "--json",
        "json_output",
        is_flag=True,
        help="Output in JSON format",
    )(f)
    return f


@click.group()
@click.version_option(version=__version__, prog_name="rootlift")
@click.pass_context
def cli(ctx):
    """
    RootLift - Securely download root-owned files from remote servers.

    A cross-platform tool for downloading files that require elevated
    permissions on remote Linux servers via SSH.
    """
    ctx.ensure_object(dict)


@cli.command()
@common_options
@click.option(
    "--host", "-H",
    required=True,
    help="Remote host to connect to",
)
@click.option(
    "--remote", "-r",
    required=True,
    help="Remote file or directory path",
)
@click.option(
    "--local", "-L",
    type=click.Path(path_type=Path),
    help="Local destination path",
)
@click.option(
    "--user", "-u",
    help="SSH username",
)
@click.option(
    "--key", "-k",
    type=click.Path(exists=True, path_type=Path),
    help="SSH private key path",
)
@click.option(
    "--port", "-P",
    type=int,
    default=22,
    help="SSH port",
)
@click.option(
    "--backend", "-b",
    type=click.Choice(["auto", "paramiko", "rsync"], case_sensitive=False),
    default="auto",
    help="Transfer backend to use",
)
@click.option(
    "--checksum",
    type=click.Choice(["none", "md5", "sha256", "sha512"], case_sensitive=False),
    default="none",
    help="Checksum algorithm for verification",
)
@click.option(
    "--timeout", "-t",
    type=int,
    default=300,
    help="Transfer timeout in seconds",
)
@click.option(
    "--retries",
    type=int,
    default=3,
    help="Number of retry attempts",
)
@click.option(
    "--bandwidth-limit",
    type=int,
    default=0,
    help="Bandwidth limit in KB/s (0 = unlimited)",
)
@click.option(
    "--dry-run", "-n",
    is_flag=True,
    help="Show what would be transferred without doing it",
)
@click.option(
    "--sudo-password",
    is_flag=True,
    help="Prompt for sudo password (for hosts without NOPASSWD)",
)
@click.pass_context
def fetch(
    ctx,
    config: Optional[Path],
    profile: Optional[str],
    log_level: str,
    quiet: bool,
    no_color: bool,
    json_output: bool,
    host: str,
    remote: str,
    local: Optional[Path],
    user: Optional[str],
    key: Optional[Path],
    port: int,
    backend: str,
    checksum: str,
    timeout: int,
    retries: int,
    bandwidth_limit: int,
    dry_run: bool,
    sudo_password: bool,
):
    """
    Download a file or directory from a remote host.

    Examples:

      rootlift fetch -H server1 -r /var/log/syslog -L ./logs/

      rootlift fetch -H server1 -r /etc/nginx/ -L ./backup/ -u admin

      rootlift fetch -c config.yaml -H prod-web -r /var/log/app.log
    """
    from rootlift.cli.fetch import execute_fetch

    # Setup logging
    setup_logging(
        level=LogLevel(log_level.lower()),
        format="json" if json_output else "text",
        quiet=quiet,
        no_color=no_color,
    )

    # Prompt for sudo password if requested
    sudo_pass = None
    if sudo_password:
        sudo_pass = click.prompt("Sudo password", hide_input=True)

    try:
        result = execute_fetch(
            config_path=config,
            profile=profile,
            host=host,
            remote_path=remote,
            local_path=local,
            user=user,
            key_path=key,
            port=port,
            backend=BackendType(backend.lower()),
            checksum=ChecksumType(checksum.lower()),
            timeout=timeout,
            retries=retries,
            bandwidth_limit=bandwidth_limit,
            dry_run=dry_run,
            json_output=json_output,
            sudo_password=sudo_pass,
        )

        if not result.success:
            sys.exit(result.exit_code)

    except RootLiftError as e:
        logger = get_logger("cli")
        logger.error(str(e))
        if json_output:
            import json
            click.echo(json.dumps({
                "success": False,
                "error": str(e),
                "error_type": e.__class__.__name__,
                "exit_code": e.exit_code,
            }))
        sys.exit(e.exit_code)

    except Exception as e:
        logger = get_logger("cli")
        logger.exception(f"Unexpected error: {e}")
        sys.exit(1)


@cli.command()
@common_options
@click.option(
    "--job", "-j",
    multiple=True,
    help="Job name(s) from configuration (can specify multiple)",
)
@click.option(
    "--all", "-a",
    "run_all",
    is_flag=True,
    help="Run all configured jobs",
)
@click.option(
    "--parallel", "-P",
    type=int,
    help="Number of parallel transfers",
)
@click.option(
    "--dry-run", "-n",
    is_flag=True,
    help="Show what would be transferred without doing it",
)
@click.option(
    "--continue-on-error",
    is_flag=True,
    help="Continue with other hosts/jobs if one fails",
)
@click.option(
    "--sudo-password",
    is_flag=True,
    help="Prompt for sudo password (for hosts without NOPASSWD)",
)
@click.pass_context
def run(
    ctx,
    config: Optional[Path],
    profile: Optional[str],
    log_level: str,
    quiet: bool,
    no_color: bool,
    json_output: bool,
    job: tuple,
    run_all: bool,
    parallel: Optional[int],
    dry_run: bool,
    continue_on_error: bool,
    sudo_password: bool,
):
    """
    Execute configured job(s).

    Run one or more named jobs from the configuration file.

    Examples:

      rootlift run -j daily-logs

      rootlift run -j job1 -j job2

      rootlift run --all

      rootlift run -c production.yaml --all --parallel 4
    """
    from rootlift.cli.run import execute_run, execute_run_all, list_available_jobs

    setup_logging(
        level=LogLevel(log_level.lower()),
        format="json" if json_output else "text",
        quiet=quiet,
        no_color=no_color,
    )

    # Prompt for sudo password if requested
    sudo_pass = None
    if sudo_password:
        sudo_pass = click.prompt("Sudo password", hide_input=True)

    try:
        # If no job specified and not --all, show available jobs
        if not job and not run_all:
            list_available_jobs(config_path=config, profile=profile, json_output=json_output)
            return

        # Run all jobs
        if run_all:
            result = execute_run_all(
                config_path=config,
                profile=profile,
                parallel=parallel,
                dry_run=dry_run,
                continue_on_error=continue_on_error,
                json_output=json_output,
                sudo_password=sudo_pass,
            )
        # Run specified job(s)
        elif len(job) == 1:
            result = execute_run(
                config_path=config,
                profile=profile,
                job_name=job[0],
                parallel=parallel,
                dry_run=dry_run,
                continue_on_error=continue_on_error,
                json_output=json_output,
                sudo_password=sudo_pass,
            )
        else:
            # Multiple jobs specified
            result = execute_run_all(
                config_path=config,
                profile=profile,
                job_names=list(job),
                parallel=parallel,
                dry_run=dry_run,
                continue_on_error=continue_on_error,
                json_output=json_output,
                sudo_password=sudo_pass,
            )

        if not result.success:
            sys.exit(result.exit_code)

    except RootLiftError as e:
        logger = get_logger("cli")
        logger.error(str(e))
        sys.exit(e.exit_code)

    except Exception as e:
        logger = get_logger("cli")
        logger.exception(f"Unexpected error: {e}")
        sys.exit(1)


@cli.command()
@common_options
@click.option(
    "--host", "-H",
    required=True,
    help="Remote host to test",
)
@click.option(
    "--user", "-u",
    help="SSH username",
)
@click.option(
    "--key", "-k",
    type=click.Path(exists=True, path_type=Path),
    help="SSH private key path",
)
@click.option(
    "--port", "-P",
    type=int,
    default=22,
    help="SSH port",
)
@click.option(
    "--test-sudo",
    is_flag=True,
    help="Test sudo access",
)
@click.option(
    "--test-path",
    help="Test access to a specific path",
)
@click.pass_context
def test(
    ctx,
    config: Optional[Path],
    profile: Optional[str],
    log_level: str,
    quiet: bool,
    no_color: bool,
    json_output: bool,
    host: str,
    user: Optional[str],
    key: Optional[Path],
    port: int,
    test_sudo: bool,
    test_path: Optional[str],
):
    """
    Test connection to a remote host.

    Verify SSH connectivity and optionally test sudo access or
    access to specific paths.

    Examples:

      rootlift test -H server1 -u admin

      rootlift test -H server1 --test-sudo

      rootlift test -H server1 --test-path /var/log/syslog
    """
    from rootlift.cli.test import execute_test

    setup_logging(
        level=LogLevel(log_level.lower()),
        format="json" if json_output else "text",
        quiet=quiet,
        no_color=no_color,
    )

    try:
        result = execute_test(
            config_path=config,
            profile=profile,
            host=host,
            user=user,
            key_path=key,
            port=port,
            test_sudo=test_sudo,
            test_path=test_path,
            json_output=json_output,
        )

        if not result.success:
            sys.exit(result.exit_code)

    except RootLiftError as e:
        logger = get_logger("cli")
        logger.error(str(e))
        sys.exit(e.exit_code)

    except Exception as e:
        logger = get_logger("cli")
        logger.exception(f"Unexpected error: {e}")
        sys.exit(1)


@cli.command(name="list")
@common_options
@click.option(
    "--hosts",
    is_flag=True,
    help="List configured hosts",
)
@click.option(
    "--jobs",
    is_flag=True,
    help="List configured jobs",
)
@click.option(
    "--paths",
    is_flag=True,
    help="List configured paths",
)
@click.pass_context
def list_cmd(
    ctx,
    config: Optional[Path],
    profile: Optional[str],
    log_level: str,
    quiet: bool,
    no_color: bool,
    json_output: bool,
    hosts: bool,
    jobs: bool,
    paths: bool,
):
    """
    List configured items.

    Display hosts, jobs, or paths from the configuration file.

    Examples:

      rootlift list --hosts

      rootlift list --jobs -c production.yaml
    """
    from rootlift.cli.list import execute_list

    setup_logging(
        level=LogLevel(log_level.lower()),
        format="json" if json_output else "text",
        quiet=quiet,
        no_color=no_color,
    )

    try:
        execute_list(
            config_path=config,
            profile=profile,
            show_hosts=hosts,
            show_jobs=jobs,
            show_paths=paths,
            json_output=json_output,
        )

    except RootLiftError as e:
        logger = get_logger("cli")
        logger.error(str(e))
        sys.exit(e.exit_code)

    except Exception as e:
        logger = get_logger("cli")
        logger.exception(f"Unexpected error: {e}")
        sys.exit(1)


@cli.command()
@click.option(
    "--output", "-o",
    type=click.Path(path_type=Path),
    help="Output file path",
)
@click.option(
    "--full",
    is_flag=True,
    help="Generate full configuration with all options",
)
def init(output: Optional[Path], full: bool):
    """
    Generate a sample configuration file.

    Create a new configuration file with example settings.

    Examples:

      rootlift init

      rootlift init -o my-config.yaml --full
    """
    from rootlift.cli.init import generate_config

    try:
        config_content = generate_config(full=full)

        if output:
            output.write_text(config_content, encoding="utf-8")
            click.echo(f"Configuration written to {output}")
        else:
            click.echo(config_content)

    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)


def main():
    """Main entry point."""
    cli()


if __name__ == "__main__":
    main()
