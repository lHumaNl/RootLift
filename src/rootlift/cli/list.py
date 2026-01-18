"""List command implementation."""

import json
from pathlib import Path
from typing import Optional

import click

from rootlift.config.loader import ConfigLoader
from rootlift.config.models import Config, StaticPathConfig, DynamicPathConfig
from rootlift.exceptions import ConfigError


def execute_list(
    config_path: Optional[Path],
    profile: Optional[str],
    show_hosts: bool,
    show_jobs: bool,
    show_paths: bool,
    json_output: bool,
) -> None:
    """
    List configured items.

    Args:
        config_path: Path to configuration file
        profile: Configuration profile
        show_hosts: List hosts
        show_jobs: List jobs
        show_paths: List paths
        json_output: JSON output mode
    """
    # Load configuration
    loader = ConfigLoader()

    if config_path:
        config = loader.load(config_path)
    else:
        config = loader.load_default()

    if config is None:
        raise ConfigError(
            "No configuration file found",
            details={"searched_paths": loader.get_search_paths()},
        )

    # Apply profile if specified
    if profile:
        config = loader.apply_profile(config, profile)

    # Default to showing all if nothing specified
    if not show_hosts and not show_jobs and not show_paths:
        show_hosts = True
        show_jobs = True
        show_paths = True

    if json_output:
        _output_json(config, show_hosts, show_jobs, show_paths)
    else:
        _output_text(config, show_hosts, show_jobs, show_paths)


def _output_json(
    config: Config,
    show_hosts: bool,
    show_jobs: bool,
    show_paths: bool,
) -> None:
    """Output configuration as JSON."""
    output = {}

    if show_hosts:
        output["hosts"] = {}
        for name, host in config.hosts.items():
            output["hosts"][name] = {
                "address": host.address,
                "credential": host.credential,
            }

        output["host_groups"] = {}
        for name, group in config.host_groups.items():
            output["host_groups"][name] = {
                "hosts": group.hosts,
            }

    if show_jobs:
        output["jobs"] = {}
        for name, job in config.jobs.items():
            job_data = {
                "host": job.host,
                "hosts": job.hosts,
                "host_group": job.host_group,
                "path": job.path,
                "paths": job.paths,
                "local_path": job.local_path,
            }
            if job.parallel_hosts:
                job_data["parallel_hosts"] = job.parallel_hosts
            if job.retries:
                job_data["retries"] = job.retries
            output["jobs"][name] = job_data

    if show_paths:
        output["paths"] = {}
        for name, path in config.paths.items():
            if isinstance(path, StaticPathConfig):
                output["paths"][name] = {
                    "type": path.type.value,
                    "remote": path.remote,
                    "exclude": path.exclude,
                }
            elif isinstance(path, DynamicPathConfig):
                output["paths"][name] = {
                    "type": path.type.value,
                    "base_path": path.base_path,
                    "selector": path.selector.value if path.selector else None,
                    "pattern": path.pattern,
                }

    click.echo(json.dumps(output, indent=2))


def _output_text(
    config: Config,
    show_hosts: bool,
    show_jobs: bool,
    show_paths: bool,
) -> None:
    """Output configuration as text."""
    if show_hosts:
        click.echo("Hosts:")
        click.echo("-" * 40)
        if config.hosts:
            for name, host in config.hosts.items():
                click.echo(f"  {name}")
                click.echo(f"    Address: {host.address}")
                if host.credential:
                    click.echo(f"    Credential: {host.credential}")
        else:
            click.echo("  (none configured)")

        click.echo("")
        click.echo("Host Groups:")
        click.echo("-" * 40)
        if config.host_groups:
            for name, group in config.host_groups.items():
                click.echo(f"  {name}")
                for host in group.hosts:
                    host_name = host.get("name", host.get("address", "unknown"))
                    click.echo(f"    - {host_name}")
        else:
            click.echo("  (none configured)")
        click.echo("")

    if show_jobs:
        click.echo("Jobs:")
        click.echo("-" * 40)
        if config.jobs:
            for name, job in config.jobs.items():
                click.echo(f"  {name}")
                if job.host:
                    click.echo(f"    Host: {job.host}")
                if job.hosts:
                    click.echo(f"    Hosts: {', '.join(job.hosts)}")
                if job.host_group:
                    click.echo(f"    Host Group: {job.host_group}")
                if job.path:
                    click.echo(f"    Path: {job.path}")
                if job.paths:
                    click.echo(f"    Paths: {', '.join(job.paths)}")
                click.echo(f"    Local: {job.local_path}")
        else:
            click.echo("  (none configured)")
        click.echo("")

    if show_paths:
        click.echo("Paths:")
        click.echo("-" * 40)
        if config.paths:
            for name, path in config.paths.items():
                click.echo(f"  {name}")
                click.echo(f"    Type: {path.type.value}")
                if isinstance(path, StaticPathConfig):
                    click.echo(f"    Remote: {path.remote}")
                    if path.exclude:
                        click.echo(f"    Exclude: {', '.join(path.exclude)}")
                elif isinstance(path, DynamicPathConfig):
                    click.echo(f"    Base: {path.base_path}")
                    if path.selector:
                        click.echo(f"    Selector: {path.selector.value}")
                    if path.pattern:
                        click.echo(f"    Pattern: {path.pattern}")
        else:
            click.echo("  (none configured)")
        click.echo("")
