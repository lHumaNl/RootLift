"""Run command implementation."""

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import List, Optional

import click

from rootlift.config.loader import ConfigLoader
from rootlift.config.models import Config
from rootlift.credentials.resolver import CredentialResolver
from rootlift.exceptions import ConfigError, RootLiftError
from rootlift.logging.handlers import get_logger
from rootlift.transfer.engine import JobResult, TransferEngine
from rootlift.transfer.progress import ProgressReporter
from rootlift.utils.helpers import format_bytes, format_duration


@dataclass
class RunResult:
    """Result of a run operation."""

    success: bool
    exit_code: int = 0
    job_name: str = ""
    total_jobs: int = 0
    successful_jobs: int = 0
    failed_jobs: int = 0
    total_bytes: int = 0
    duration: float = 0.0
    errors: List[str] = None

    def __post_init__(self):
        if self.errors is None:
            self.errors = []


def execute_run(
    config_path: Optional[Path],
    profile: Optional[str],
    job_name: str,
    parallel: Optional[int],
    dry_run: bool,
    continue_on_error: bool,
    json_output: bool,
    sudo_password: Optional[str] = None,
) -> RunResult:
    """
    Execute a configured job.

    Args:
        config_path: Path to configuration file
        profile: Configuration profile
        job_name: Name of job to execute
        parallel: Number of parallel transfers
        dry_run: Dry run mode
        continue_on_error: Continue on failures
        json_output: JSON output mode
        sudo_password: Optional sudo password for remote commands

    Returns:
        RunResult with operation status
    """
    logger = get_logger("cli.run")
    start_time = datetime.now()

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

    # Find job
    job_config = config.get_job(job_name)
    if not job_config:
        raise ConfigError(
            f"Job not found: {job_name}",
            details={"available_jobs": list(config.jobs.keys())},
        )

    # Create credential resolver with CLI args
    cli_args = {}
    if sudo_password:
        cli_args["sudo_password"] = sudo_password

    credential_resolver = CredentialResolver(cli_args=cli_args)
    if config.credentials:
        credential_resolver.add_credentials_data(config.credentials)

    # Create progress reporter
    progress = ProgressReporter(show_progress_bar=not json_output)

    # Create transfer engine
    engine = TransferEngine(
        config=config,
        credential_resolver=credential_resolver,
        progress_reporter=progress,
        dry_run=dry_run,
    )

    if not json_output and not dry_run:
        click.echo(f"Executing job: {job_name}")

    try:
        # Execute job
        results = engine.execute_job(
            job_config=job_config,
            parallel_hosts=parallel,
        )

        duration = (datetime.now() - start_time).total_seconds()

        # Process results
        return _process_results(
            job_name=job_name,
            results=results,
            duration=duration,
            continue_on_error=continue_on_error,
            json_output=json_output,
        )

    except RootLiftError as e:
        duration = (datetime.now() - start_time).total_seconds()
        _output_error(
            job_name=job_name,
            error=str(e),
            duration=duration,
            json_output=json_output,
        )
        return RunResult(
            success=False,
            exit_code=e.exit_code,
            job_name=job_name,
            duration=duration,
            errors=[str(e)],
        )


def _process_results(
    job_name: str,
    results: List[JobResult],
    duration: float,
    continue_on_error: bool,
    json_output: bool,
) -> RunResult:
    """Process job results and output summary."""
    successful = [r for r in results if r.success]
    failed = [r for r in results if not r.success]

    total_bytes = sum(
        r.transfer_result.bytes_transferred
        for r in successful
        if r.transfer_result
    )

    errors = [r.error for r in failed if r.error]

    run_result = RunResult(
        success=len(failed) == 0 or continue_on_error,
        exit_code=0 if len(failed) == 0 else 1,
        job_name=job_name,
        total_jobs=len(results),
        successful_jobs=len(successful),
        failed_jobs=len(failed),
        total_bytes=total_bytes,
        duration=duration,
        errors=errors,
    )

    if json_output:
        _output_json(run_result, results)
    else:
        _output_summary(run_result, results)

    return run_result


def _output_json(run_result: RunResult, results: List[JobResult]) -> None:
    """Output results as JSON."""
    output = {
        "success": run_result.success,
        "job_name": run_result.job_name,
        "summary": {
            "total": run_result.total_jobs,
            "successful": run_result.successful_jobs,
            "failed": run_result.failed_jobs,
            "total_bytes": run_result.total_bytes,
            "duration_seconds": run_result.duration,
        },
        "transfers": [],
    }

    for result in results:
        transfer = {
            "host": result.job.host,
            "remote_path": result.job.remote_path,
            "local_path": result.job.local_path,
            "success": result.success,
            "retries": result.retries,
        }

        if result.transfer_result:
            transfer["bytes_transferred"] = result.transfer_result.bytes_transferred
            transfer["backend"] = result.transfer_result.backend
            if result.transfer_result.checksum:
                transfer["checksum"] = result.transfer_result.checksum

        if result.error:
            transfer["error"] = result.error

        output["transfers"].append(transfer)

    if run_result.errors:
        output["errors"] = run_result.errors

    click.echo(json.dumps(output, indent=2))


def _output_summary(run_result: RunResult, results: List[JobResult]) -> None:
    """Output results as text summary."""
    click.echo("")
    click.echo("=" * 60)
    click.echo(f"Job: {run_result.job_name}")
    click.echo("=" * 60)

    # Summary
    click.echo(f"Total transfers:  {run_result.total_jobs}")
    click.echo(f"Successful:       {run_result.successful_jobs}")
    click.echo(f"Failed:           {run_result.failed_jobs}")
    click.echo(f"Total size:       {format_bytes(run_result.total_bytes)}")
    click.echo(f"Duration:         {format_duration(run_result.duration)}")

    # Successful transfers
    if run_result.successful_jobs > 0:
        click.echo("")
        click.echo("Successful transfers:")
        for result in results:
            if result.success:
                size = format_bytes(result.transfer_result.bytes_transferred) if result.transfer_result else "0 B"
                click.echo(f"  {result.job.host}:{result.job.remote_path} -> {result.job.local_path} ({size})")

    # Failed transfers
    if run_result.failed_jobs > 0:
        click.echo("")
        click.echo("Failed transfers:")
        for result in results:
            if not result.success:
                click.echo(f"  {result.job.host}:{result.job.remote_path}")
                click.echo(f"    Error: {result.error}")

    click.echo("")
    if run_result.success:
        click.echo("Job completed successfully.")
    else:
        click.echo("Job completed with errors.")


def _output_error(
    job_name: str,
    error: str,
    duration: float,
    json_output: bool,
) -> None:
    """Output error information."""
    if json_output:
        click.echo(json.dumps({
            "success": False,
            "job_name": job_name,
            "error": error,
            "duration_seconds": duration,
        }, indent=2))
    else:
        click.echo(f"Job '{job_name}' failed: {error}", err=True)


def list_available_jobs(
    config_path: Optional[Path],
    profile: Optional[str],
    json_output: bool,
) -> None:
    """List available jobs from configuration."""
    loader = ConfigLoader()

    if config_path:
        config = loader.load(config_path)
    else:
        config = loader.load_default()

    if config is None:
        if json_output:
            click.echo(json.dumps({"error": "No configuration file found", "jobs": []}, indent=2))
        else:
            click.echo("No configuration file found. Create one with 'rootlift init'")
        return

    if profile:
        config = loader.apply_profile(config, profile)

    jobs = list(config.jobs.keys())

    if json_output:
        click.echo(json.dumps({"jobs": jobs}, indent=2))
    else:
        if not jobs:
            click.echo("No jobs configured.")
        else:
            click.echo("Available jobs:")
            for job_name in jobs:
                job = config.jobs[job_name]
                host_info = job.host or f"{len(job.hosts)} hosts"
                click.echo(f"  - {job_name} ({host_info})")
            click.echo("")
            click.echo("Usage:")
            click.echo("  rootlift run -j <job_name>      Run specific job")
            click.echo("  rootlift run -j job1 -j job2    Run multiple jobs")
            click.echo("  rootlift run --all              Run all jobs")


def execute_run_all(
    config_path: Optional[Path],
    profile: Optional[str],
    job_names: Optional[List[str]] = None,
    parallel: Optional[int] = None,
    dry_run: bool = False,
    continue_on_error: bool = False,
    json_output: bool = False,
    sudo_password: Optional[str] = None,
) -> RunResult:
    """
    Execute multiple jobs (or all jobs).

    Args:
        config_path: Path to configuration file
        profile: Configuration profile
        job_names: List of job names to run (None = all jobs)
        parallel: Number of parallel transfers
        dry_run: Dry run mode
        continue_on_error: Continue on failures
        json_output: JSON output mode
        sudo_password: Optional sudo password for remote commands

    Returns:
        Combined RunResult
    """
    logger = get_logger("cli.run")
    start_time = datetime.now()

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

    if profile:
        config = loader.apply_profile(config, profile)

    # Determine which jobs to run
    if job_names:
        jobs_to_run = job_names
    else:
        jobs_to_run = list(config.jobs.keys())

    if not jobs_to_run:
        if json_output:
            click.echo(json.dumps({"success": True, "message": "No jobs to run"}, indent=2))
        else:
            click.echo("No jobs configured.")
        return RunResult(success=True)

    # Run jobs sequentially
    all_results: List[RunResult] = []
    total_successful = 0
    total_failed = 0
    total_bytes = 0
    all_errors: List[str] = []

    if not json_output:
        click.echo(f"Running {len(jobs_to_run)} job(s): {', '.join(jobs_to_run)}")
        click.echo("")

    for job_name in jobs_to_run:
        try:
            result = execute_run(
                config_path=config_path,
                profile=profile,
                job_name=job_name,
                parallel=parallel,
                dry_run=dry_run,
                continue_on_error=continue_on_error,
                json_output=json_output,
                sudo_password=sudo_password,
            )
            all_results.append(result)
            total_successful += result.successful_jobs
            total_failed += result.failed_jobs
            total_bytes += result.total_bytes

            if result.errors:
                all_errors.extend(result.errors)

            if not result.success and not continue_on_error:
                break

        except RootLiftError as e:
            all_errors.append(f"{job_name}: {str(e)}")
            if not continue_on_error:
                break

    duration = (datetime.now() - start_time).total_seconds()

    # Output combined summary
    combined_result = RunResult(
        success=total_failed == 0 or continue_on_error,
        exit_code=0 if total_failed == 0 else 1,
        job_name=", ".join(jobs_to_run),
        total_jobs=total_successful + total_failed,
        successful_jobs=total_successful,
        failed_jobs=total_failed,
        total_bytes=total_bytes,
        duration=duration,
        errors=all_errors,
    )

    if not json_output:
        click.echo("")
        click.echo("=" * 60)
        click.echo("Combined Summary")
        click.echo("=" * 60)
        click.echo(f"Jobs run:         {len(jobs_to_run)}")
        click.echo(f"Total transfers:  {combined_result.total_jobs}")
        click.echo(f"Successful:       {combined_result.successful_jobs}")
        click.echo(f"Failed:           {combined_result.failed_jobs}")
        click.echo(f"Total size:       {format_bytes(combined_result.total_bytes)}")
        click.echo(f"Duration:         {format_duration(combined_result.duration)}")

        if combined_result.success:
            click.echo("\nAll jobs completed successfully.")
        else:
            click.echo("\nSome jobs completed with errors.")

    return combined_result
