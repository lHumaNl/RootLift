"""Transfer engine - orchestrates file transfers."""

import concurrent.futures
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from rootlift.backends.base import BaseBackend, TransferResult
from rootlift.backends.selector import select_backend
from rootlift.config.models import (
    BackendType,
    ChecksumType,
    Config,
    DynamicPathConfig,
    JobConfig,
    PathConfig,
    SelectorType,
    StaticPathConfig,
    SudoMode,
)
from rootlift.credentials.resolver import Credential, CredentialResolver
from rootlift.exceptions import (
    FileNotFoundError,
    PartialFailureError,
    RootLiftError,
    TransferError,
)
from rootlift.retry.handler import RetryConfig, RetryHandler
from rootlift.transfer.checksum import ChecksumValidator
from rootlift.transfer.progress import ProgressCallback, ProgressReporter
from rootlift.utils.helpers import ensure_dir
from rootlift.utils.templates import TemplateContext, render_template


@dataclass
class TransferJob:
    """A single transfer job to execute."""

    host: str
    address: str
    remote_path: str
    local_path: str
    credential: Credential
    is_directory: bool = False
    exclude: List[str] = field(default_factory=list)
    checksum: ChecksumType = ChecksumType.NONE
    timeout: int = 300
    retries: int = 3
    bandwidth_limit: int = 0
    backend_type: BackendType = BackendType.AUTO
    host_key_check: str = "strict"
    sudo: SudoMode = SudoMode.AUTO
    sudo_password: Optional[str] = None


@dataclass
class JobResult:
    """Result of a job execution."""

    job: TransferJob
    transfer_result: Optional[TransferResult] = None
    error: Optional[str] = None
    retries: int = 0

    @property
    def success(self) -> bool:
        """Check if job succeeded."""
        return self.transfer_result is not None and self.transfer_result.success


class TransferEngine:
    """Orchestrates file transfers."""

    def __init__(
        self,
        config: Config,
        credential_resolver: CredentialResolver,
        progress_reporter: Optional[ProgressReporter] = None,
        dry_run: bool = False,
    ) -> None:
        """
        Initialize transfer engine.

        Args:
            config: Configuration object
            credential_resolver: Credential resolver
            progress_reporter: Progress reporter
            dry_run: If True, don't actually transfer files
        """
        self.config = config
        self.credential_resolver = credential_resolver
        self.progress = progress_reporter or ProgressReporter()
        self.dry_run = dry_run

    def execute_job(
        self,
        job_config: JobConfig,
        parallel_hosts: Optional[int] = None,
    ) -> List[JobResult]:
        """
        Execute a configured job.

        Args:
            job_config: Job configuration
            parallel_hosts: Override parallel hosts count

        Returns:
            List of job results
        """
        # Build transfer jobs from config
        jobs = self._build_jobs_from_config(job_config)

        if not jobs:
            return []

        # Determine parallelism
        max_parallel = parallel_hosts or job_config.parallel_hosts or 1

        return self.execute_jobs(jobs, max_parallel)

    def execute_jobs(
        self,
        jobs: List[TransferJob],
        max_parallel: int = 1,
    ) -> List[JobResult]:
        """
        Execute multiple transfer jobs.

        Args:
            jobs: List of transfer jobs
            max_parallel: Maximum parallel transfers

        Returns:
            List of job results
        """
        self.progress.start_overall(len(jobs))
        results: List[JobResult] = []

        if max_parallel <= 1:
            # Sequential execution
            for job in jobs:
                result = self._execute_single_job(job)
                results.append(result)
        else:
            # Parallel execution
            with concurrent.futures.ThreadPoolExecutor(max_workers=max_parallel) as executor:
                future_to_job = {
                    executor.submit(self._execute_single_job, job): job
                    for job in jobs
                }

                for future in concurrent.futures.as_completed(future_to_job):
                    result = future.result()
                    results.append(result)

        return results

    def execute_single(
        self,
        host: str,
        remote_path: str,
        local_path: str,
        user: Optional[str] = None,
        key: Optional[str] = None,
        port: int = 22,
        checksum: ChecksumType = ChecksumType.NONE,
        backend_type: BackendType = BackendType.AUTO,
    ) -> TransferResult:
        """
        Execute a single ad-hoc transfer.

        Args:
            host: Remote hostname
            remote_path: Remote file path
            local_path: Local destination path
            user: SSH username
            key: SSH key path
            port: SSH port
            checksum: Checksum algorithm
            backend_type: Backend to use

        Returns:
            Transfer result
        """
        credential = Credential(
            user=user or "",
            ssh_key_path=key,
            port=port,
        )

        job = TransferJob(
            host=host,
            address=host,
            remote_path=remote_path,
            local_path=local_path,
            credential=credential,
            checksum=checksum,
            backend_type=backend_type,
        )

        result = self._execute_single_job(job)
        if result.transfer_result:
            return result.transfer_result

        raise TransferError(
            result.error or "Transfer failed",
            details={"host": host, "remote_path": remote_path},
        )

    def _execute_single_job(self, job: TransferJob) -> JobResult:
        """Execute a single transfer job with retries."""
        job_key = f"{job.host}:{job.remote_path}"

        self.progress.start_transfer(
            key=job_key,
            remote_path=job.remote_path,
            host=job.host,
        )

        if self.dry_run:
            # Dry run - just report what would happen
            result = TransferResult(
                success=True,
                remote_path=job.remote_path,
                local_path=job.local_path,
                backend="dry-run",
            )
            self.progress.complete_transfer(job_key, 0)
            return JobResult(job=job, transfer_result=result)

        # Set up retry handler
        retry_config = RetryConfig(
            max_attempts=job.retries,
            initial_delay=5.0,
        )
        retry_handler = RetryHandler(retry_config)

        last_error: Optional[str] = None
        retries = 0

        while True:
            try:
                result = self._do_transfer(job)

                if result.success:
                    # Verify checksum if requested
                    if job.checksum != ChecksumType.NONE and result.checksum:
                        self._verify_checksum(
                            Path(job.local_path),
                            result.checksum,
                            job.checksum,
                        )

                    self.progress.complete_transfer(
                        job_key,
                        result.bytes_transferred,
                    )
                    return JobResult(
                        job=job,
                        transfer_result=result,
                        retries=retries,
                    )
                else:
                    last_error = result.error

                    if retry_handler.should_retry(
                        TransferError(result.error or "Transfer failed")
                    ):
                        retries += 1
                        retry_handler.wait_before_retry()
                        continue
                    break

            except RootLiftError as e:
                last_error = str(e)
                if retry_handler.should_retry(e):
                    retries += 1
                    retry_handler.wait_before_retry()
                    continue
                break

            except Exception as e:
                last_error = str(e)
                break

        self.progress.complete_transfer(job_key, 0, last_error)
        return JobResult(
            job=job,
            error=last_error,
            retries=retries,
        )

    def _do_transfer(self, job: TransferJob) -> TransferResult:
        """Perform the actual transfer."""
        # Determine sudo password (from job or credential)
        sudo_password = job.sudo_password or job.credential.sudo_password

        # Select and configure backend
        backend = select_backend(
            backend_type=job.backend_type,
            host=job.address,
            port=job.credential.port,
            user=job.credential.user,
            key_path=job.credential.ssh_key_path,
            key_content=job.credential.ssh_key_content,
            key_passphrase=job.credential.ssh_key_passphrase,
            transfer_timeout=job.timeout,
            bandwidth_limit=job.bandwidth_limit,
            host_key_check=job.host_key_check,
            sudo=job.sudo,
            sudo_password=sudo_password,
        )

        job_key = f"{job.host}:{job.remote_path}"
        progress_callback = self.progress.create_callback(job_key)

        try:
            backend.connect()

            # Check if path exists
            if not backend.path_exists(job.remote_path):
                raise FileNotFoundError(
                    f"Remote path not found: {job.remote_path}",
                    details={"remote_path": job.remote_path, "host": job.host},
                )

            # Determine final local path
            local_path_str = job.local_path
            is_dir_target = local_path_str.endswith("/") or local_path_str.endswith("\\")

            # For file transfers to directory target, append remote filename
            is_remote_dir = job.is_directory or backend.is_directory(job.remote_path)

            if not is_remote_dir and is_dir_target:
                remote_filename = Path(job.remote_path).name
                local_path_str = str(Path(local_path_str) / remote_filename)

            local_path = Path(local_path_str)

            # Ensure local directory exists
            ensure_dir(local_path.parent if not is_remote_dir else local_path)

            # Perform transfer
            if is_remote_dir:
                result = backend.fetch_directory(
                    remote_path=job.remote_path,
                    local_path=str(local_path),
                    exclude=job.exclude,
                    progress_callback=progress_callback,
                )
            else:
                result = backend.fetch_file(
                    remote_path=job.remote_path,
                    local_path=str(local_path),
                    progress_callback=progress_callback,
                )

            # Get remote checksum if needed
            if job.checksum != ChecksumType.NONE:
                checksum = backend.get_remote_checksum(
                    job.remote_path,
                    job.checksum.value,
                )
                result.checksum = checksum

            return result

        finally:
            backend.disconnect()

    def _verify_checksum(
        self,
        local_path: Path,
        remote_checksum: str,
        algorithm: ChecksumType,
    ) -> None:
        """Verify downloaded file checksum."""
        if algorithm == ChecksumType.NONE:
            return

        validator = ChecksumValidator(algorithm)
        validator.verify(local_path, remote_checksum)

    def _build_jobs_from_config(
        self,
        job_config: JobConfig,
    ) -> List[TransferJob]:
        """Build transfer jobs from job configuration."""
        jobs: List[TransferJob] = []

        # Get hosts for this job
        hosts = self._get_job_hosts(job_config)
        if not hosts:
            return jobs

        # Get paths for this job
        paths = self._get_job_paths(job_config)
        if not paths:
            return jobs

        # Build context for template rendering
        for host_name, host_config in hosts:
            for path_config in paths:
                job = self._create_transfer_job(
                    job_config=job_config,
                    host_name=host_name,
                    host_config=host_config,
                    path_config=path_config,
                )
                if job:
                    jobs.append(job)

        return jobs

    def _get_job_hosts(
        self,
        job_config: JobConfig,
    ) -> List[tuple[str, Dict[str, Any]]]:
        """Get hosts for a job."""
        hosts = []

        # Single host
        if job_config.host:
            host_cfg = self.config.get_host(job_config.host)
            if host_cfg:
                host_dict = {
                    "address": host_cfg.address,
                    "credential": host_cfg.credential,
                    "user": host_cfg.user,
                    "key": host_cfg.key,
                    "port": host_cfg.port,
                }
                hosts.append((host_cfg.name, host_dict))

        # Multiple hosts
        for host_name in job_config.hosts:
            host_cfg = self.config.get_host(host_name)
            if host_cfg:
                host_dict = {
                    "address": host_cfg.address,
                    "credential": host_cfg.credential,
                    "user": host_cfg.user,
                    "key": host_cfg.key,
                    "port": host_cfg.port,
                }
                hosts.append((host_cfg.name, host_dict))

        # Host group
        if job_config.host_group:
            group = self.config.host_groups.get(job_config.host_group)
            if group:
                for host_entry in group.hosts:
                    name = host_entry.get("name", host_entry.get("address", ""))
                    hosts.append((name, host_entry))

        return hosts

    def _get_job_paths(
        self,
        job_config: JobConfig,
    ) -> List[PathConfig]:
        """Get paths for a job."""
        paths: List[PathConfig] = []

        # Single path reference
        if job_config.path:
            path_config = self.config.get_path(job_config.path)
            if path_config:
                paths.append(path_config)

        # Multiple path references
        for path_name in job_config.paths:
            path_config = self.config.get_path(path_name)
            if path_config:
                paths.append(path_config)

        # Inline path
        if job_config.inline_path:
            inline = job_config.inline_path
            if inline.remote:
                paths.append(StaticPathConfig(
                    name="inline",
                    type=inline.type,
                    remote=inline.remote,
                ))

        return paths

    def _create_transfer_job(
        self,
        job_config: JobConfig,
        host_name: str,
        host_config: Dict[str, Any],
        path_config: PathConfig,
    ) -> Optional[TransferJob]:
        """Create a transfer job for a host and path."""
        # Resolve credential
        credential = self.credential_resolver.resolve_for_host(
            host_config,
            defaults={
                "user": self.config.defaults.user,
                "key": self.config.defaults.key,
                "port": self.config.defaults.port,
            },
        )

        # Determine remote path and path-specific settings
        if isinstance(path_config, StaticPathConfig):
            remote_path = path_config.remote
            is_directory = path_config.type.value == "directory"
            exclude = path_config.exclude
            path_sudo = path_config.sudo
        else:
            # Dynamic path - would need to resolve on remote
            remote_path = path_config.base_path
            is_directory = path_config.type.value == "directory"
            exclude = []
            path_sudo = path_config.sudo

        # Resolve sudo setting (priority: job -> path -> defaults)
        sudo = job_config.sudo or path_sudo or self.config.defaults.sudo

        # Render local path template
        context = TemplateContext(
            host=host_name,
            address=host_config.get("address", ""),
            user=credential.user,
            job_name=job_config.name,
            path_name=path_config.name,
        )
        local_path = render_template(job_config.local_path, context)

        return TransferJob(
            host=host_name,
            address=host_config.get("address", host_name),
            remote_path=remote_path,
            local_path=local_path,
            credential=credential,
            is_directory=is_directory,
            exclude=exclude,
            checksum=job_config.checksum or self.config.defaults.checksum,
            timeout=job_config.timeout or self.config.defaults.transfer_timeout,
            retries=job_config.retries or self.config.defaults.retries,
            bandwidth_limit=job_config.bandwidth_limit or self.config.defaults.bandwidth_limit,
            backend_type=self.config.defaults.backend,
            host_key_check=self.config.defaults.host_key_check.value,
            sudo=sudo,
        )
