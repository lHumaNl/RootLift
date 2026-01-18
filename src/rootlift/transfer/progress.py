"""Progress reporting for transfers."""

import sys
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Callable, Dict, List, Optional

from rootlift.utils.helpers import format_bytes, format_duration, is_interactive


# Progress callback type
ProgressCallback = Callable[[int, int, float], None]


@dataclass
class TransferProgress:
    """Tracks progress of a single transfer."""

    remote_path: str
    host: str
    total_bytes: int = 0
    transferred_bytes: int = 0
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error: Optional[str] = None

    @property
    def percent(self) -> float:
        """Get completion percentage."""
        if self.total_bytes <= 0:
            return 0.0
        return min(100.0, (self.transferred_bytes / self.total_bytes) * 100)

    @property
    def elapsed_seconds(self) -> float:
        """Get elapsed time in seconds."""
        if not self.started_at:
            return 0.0
        end_time = self.completed_at or datetime.now()
        return (end_time - self.started_at).total_seconds()

    @property
    def speed_bps(self) -> float:
        """Get transfer speed in bytes per second."""
        elapsed = self.elapsed_seconds
        if elapsed <= 0:
            return 0.0
        return self.transferred_bytes / elapsed

    @property
    def eta_seconds(self) -> float:
        """Get estimated time to completion in seconds."""
        if self.speed_bps <= 0:
            return 0.0
        remaining_bytes = self.total_bytes - self.transferred_bytes
        if remaining_bytes <= 0:
            return 0.0
        return remaining_bytes / self.speed_bps

    @property
    def is_complete(self) -> bool:
        """Check if transfer is complete."""
        return self.completed_at is not None


@dataclass
class OverallProgress:
    """Tracks progress across multiple transfers."""

    total_jobs: int = 0
    completed_jobs: int = 0
    failed_jobs: int = 0
    in_progress_jobs: int = 0
    pending_jobs: int = 0
    total_bytes: int = 0
    transferred_bytes: int = 0
    started_at: Optional[datetime] = None
    transfers: Dict[str, TransferProgress] = field(default_factory=dict)

    def add_transfer(self, key: str, progress: TransferProgress) -> None:
        """Add a transfer to track."""
        self.transfers[key] = progress
        self.total_bytes += progress.total_bytes

    def update_transfer(self, key: str, transferred: int) -> None:
        """Update transfer progress."""
        if key in self.transfers:
            old_transferred = self.transfers[key].transferred_bytes
            self.transfers[key].transferred_bytes = transferred
            self.transferred_bytes += transferred - old_transferred

    def complete_transfer(self, key: str, error: Optional[str] = None) -> None:
        """Mark transfer as complete."""
        if key in self.transfers:
            self.transfers[key].completed_at = datetime.now()
            self.transfers[key].error = error
            self.in_progress_jobs -= 1
            if error:
                self.failed_jobs += 1
            else:
                self.completed_jobs += 1

    @property
    def percent(self) -> float:
        """Get overall completion percentage."""
        if self.total_bytes <= 0:
            return 0.0
        return min(100.0, (self.transferred_bytes / self.total_bytes) * 100)


class ProgressReporter:
    """Reports transfer progress to console."""

    def __init__(
        self,
        quiet: bool = False,
        json_output: bool = False,
        show_progress_bar: bool = True,
    ) -> None:
        """
        Initialize progress reporter.

        Args:
            quiet: Suppress progress output
            json_output: Output JSON format
            show_progress_bar: Show progress bar (if interactive)
        """
        self.quiet = quiet
        self.json_output = json_output
        self.show_progress_bar = show_progress_bar and is_interactive()
        self._last_line_length = 0
        self._overall = OverallProgress()

    def start_overall(self, total_jobs: int) -> None:
        """Start overall progress tracking."""
        self._overall = OverallProgress(
            total_jobs=total_jobs,
            pending_jobs=total_jobs,
            started_at=datetime.now(),
        )

    def start_transfer(
        self,
        key: str,
        remote_path: str,
        host: str,
        total_bytes: int = 0,
    ) -> None:
        """Start tracking a transfer."""
        progress = TransferProgress(
            remote_path=remote_path,
            host=host,
            total_bytes=total_bytes,
            started_at=datetime.now(),
        )
        self._overall.add_transfer(key, progress)
        self._overall.pending_jobs -= 1
        self._overall.in_progress_jobs += 1

        if not self.quiet and not self.json_output:
            self._print_transfer_start(host, remote_path)

    def update_transfer(
        self,
        key: str,
        transferred: int,
        total: Optional[int] = None,
    ) -> None:
        """Update transfer progress."""
        if key in self._overall.transfers:
            if total is not None:
                self._overall.transfers[key].total_bytes = total
            self._overall.update_transfer(key, transferred)

            if self.show_progress_bar and not self.quiet:
                self._print_progress_bar(self._overall.transfers[key])

    def complete_transfer(
        self,
        key: str,
        bytes_transferred: int,
        error: Optional[str] = None,
    ) -> None:
        """Mark transfer as complete."""
        self._overall.complete_transfer(key, error)

        if not self.quiet and not self.json_output:
            if self.show_progress_bar:
                self._clear_line()
            self._print_transfer_complete(key, bytes_transferred, error)

    def create_callback(self, key: str) -> ProgressCallback:
        """Create a progress callback for a transfer."""
        def callback(transferred: int, total: int, speed: float) -> None:
            self.update_transfer(key, transferred, total)
        return callback

    def get_summary(self) -> Dict:
        """Get summary of all transfers."""
        return {
            "total_jobs": self._overall.total_jobs,
            "completed": self._overall.completed_jobs,
            "failed": self._overall.failed_jobs,
            "total_bytes": self._overall.total_bytes,
            "transferred_bytes": self._overall.transferred_bytes,
            "elapsed_seconds": (
                (datetime.now() - self._overall.started_at).total_seconds()
                if self._overall.started_at else 0
            ),
        }

    def _print_transfer_start(self, host: str, remote_path: str) -> None:
        """Print transfer start message."""
        print(f"[{host}] Starting: {remote_path}")

    def _print_transfer_complete(
        self,
        key: str,
        bytes_transferred: int,
        error: Optional[str] = None,
    ) -> None:
        """Print transfer completion message."""
        transfer = self._overall.transfers.get(key)
        if not transfer:
            return

        if error:
            print(f"[{transfer.host}] FAILED: {transfer.remote_path}")
            print(f"  Error: {error}")
        else:
            duration = format_duration(transfer.elapsed_seconds)
            size = format_bytes(bytes_transferred)
            speed = format_bytes(int(transfer.speed_bps)) + "/s"
            print(f"[{transfer.host}] Done: {transfer.remote_path} ({size} in {duration}, {speed})")

    def _print_progress_bar(self, progress: TransferProgress) -> None:
        """Print progress bar."""
        self._clear_line()

        # Build progress bar
        bar_width = 30
        filled = int(bar_width * progress.percent / 100)
        bar = "=" * filled + "-" * (bar_width - filled)

        # Format sizes
        transferred = format_bytes(progress.transferred_bytes)
        total = format_bytes(progress.total_bytes) if progress.total_bytes > 0 else "?"
        speed = format_bytes(int(progress.speed_bps)) + "/s"
        eta = format_duration(progress.eta_seconds) if progress.eta_seconds > 0 else "--"

        line = f"[{bar}] {progress.percent:5.1f}% {transferred}/{total} @ {speed} ETA {eta}"

        # Print without newline
        sys.stdout.write(f"\r{line}")
        sys.stdout.flush()
        self._last_line_length = len(line)

    def _clear_line(self) -> None:
        """Clear current line."""
        if self._last_line_length > 0:
            sys.stdout.write("\r" + " " * self._last_line_length + "\r")
            sys.stdout.flush()
            self._last_line_length = 0


class QuietProgressReporter(ProgressReporter):
    """Progress reporter that outputs nothing."""

    def __init__(self) -> None:
        super().__init__(quiet=True)

    def start_transfer(self, *args, **kwargs) -> None:
        pass

    def update_transfer(self, *args, **kwargs) -> None:
        pass

    def complete_transfer(self, *args, **kwargs) -> None:
        pass

    def _print_transfer_start(self, *args) -> None:
        pass

    def _print_transfer_complete(self, *args) -> None:
        pass

    def _print_progress_bar(self, *args) -> None:
        pass
