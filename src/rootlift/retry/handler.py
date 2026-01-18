"""Retry handling with exponential backoff."""

import random
import time
from dataclasses import dataclass
from typing import Any, Callable, Optional, TypeVar

from rootlift.exceptions import is_retryable, RootLiftError


T = TypeVar("T")


@dataclass
class RetryConfig:
    """Configuration for retry behavior."""

    max_attempts: int = 3
    initial_delay: float = 5.0
    max_delay: float = 300.0
    backoff_multiplier: float = 2.0
    jitter: bool = True
    jitter_factor: float = 0.5

    def calculate_delay(self, attempt: int) -> float:
        """
        Calculate delay before next retry.

        Args:
            attempt: Current attempt number (0-indexed)

        Returns:
            Delay in seconds
        """
        # Exponential backoff
        delay = self.initial_delay * (self.backoff_multiplier ** attempt)

        # Add jitter
        if self.jitter:
            jitter_range = delay * self.jitter_factor
            delay += random.uniform(0, jitter_range)

        # Cap at max delay
        return min(delay, self.max_delay)


class RetryHandler:
    """Handles retry logic for operations."""

    def __init__(self, config: Optional[RetryConfig] = None) -> None:
        """
        Initialize retry handler.

        Args:
            config: Retry configuration
        """
        self.config = config or RetryConfig()
        self._current_attempt = 0
        self._last_error: Optional[Exception] = None

    def reset(self) -> None:
        """Reset retry state."""
        self._current_attempt = 0
        self._last_error = None

    @property
    def attempt(self) -> int:
        """Get current attempt number (1-indexed)."""
        return self._current_attempt + 1

    @property
    def remaining_attempts(self) -> int:
        """Get remaining retry attempts."""
        return max(0, self.config.max_attempts - self._current_attempt)

    def should_retry(self, error: Exception) -> bool:
        """
        Check if operation should be retried.

        Args:
            error: The exception that occurred

        Returns:
            True if should retry
        """
        self._last_error = error

        # Check if we have attempts left
        if self._current_attempt >= self.config.max_attempts:
            return False

        # Check if error is retryable
        return is_retryable(error)

    def wait_before_retry(self) -> float:
        """
        Wait before next retry attempt.

        Returns:
            Actual delay used
        """
        delay = self.config.calculate_delay(self._current_attempt)
        time.sleep(delay)
        self._current_attempt += 1
        return delay

    def execute_with_retry(
        self,
        func: Callable[[], T],
        on_retry: Optional[Callable[[int, Exception, float], None]] = None,
    ) -> T:
        """
        Execute function with retry logic.

        Args:
            func: Function to execute
            on_retry: Optional callback called before each retry
                     (attempt, error, delay)

        Returns:
            Function result

        Raises:
            The last exception if all retries fail
        """
        self.reset()

        while True:
            try:
                return func()
            except Exception as e:
                if not self.should_retry(e):
                    raise

                delay = self.config.calculate_delay(self._current_attempt)

                if on_retry:
                    on_retry(self._current_attempt + 1, e, delay)

                self.wait_before_retry()


async def retry_with_backoff_async(
    func: Callable[[], T],
    max_attempts: int = 3,
    initial_delay: float = 5.0,
    max_delay: float = 300.0,
    backoff_multiplier: float = 2.0,
    on_retry: Optional[Callable[[int, Exception, float], None]] = None,
) -> T:
    """
    Execute async function with exponential backoff retry.

    Args:
        func: Async function to execute
        max_attempts: Maximum retry attempts
        initial_delay: Initial delay in seconds
        max_delay: Maximum delay in seconds
        backoff_multiplier: Backoff multiplier
        on_retry: Optional callback before retry

    Returns:
        Function result

    Raises:
        The last exception if all retries fail
    """
    import asyncio

    config = RetryConfig(
        max_attempts=max_attempts,
        initial_delay=initial_delay,
        max_delay=max_delay,
        backoff_multiplier=backoff_multiplier,
    )

    attempt = 0
    last_error: Optional[Exception] = None

    while attempt < max_attempts:
        try:
            result = func()
            # Handle coroutines
            if asyncio.iscoroutine(result):
                return await result
            return result
        except Exception as e:
            last_error = e

            if not is_retryable(e) or attempt >= max_attempts - 1:
                raise

            delay = config.calculate_delay(attempt)

            if on_retry:
                on_retry(attempt + 1, e, delay)

            await asyncio.sleep(delay)
            attempt += 1

    # Should not reach here, but just in case
    if last_error:
        raise last_error
    raise RuntimeError("Retry logic error")


def retry_with_backoff(
    func: Callable[[], T],
    max_attempts: int = 3,
    initial_delay: float = 5.0,
    max_delay: float = 300.0,
    backoff_multiplier: float = 2.0,
    on_retry: Optional[Callable[[int, Exception, float], None]] = None,
) -> T:
    """
    Execute function with exponential backoff retry.

    Args:
        func: Function to execute
        max_attempts: Maximum retry attempts
        initial_delay: Initial delay in seconds
        max_delay: Maximum delay in seconds
        backoff_multiplier: Backoff multiplier
        on_retry: Optional callback before retry

    Returns:
        Function result

    Raises:
        The last exception if all retries fail
    """
    config = RetryConfig(
        max_attempts=max_attempts,
        initial_delay=initial_delay,
        max_delay=max_delay,
        backoff_multiplier=backoff_multiplier,
    )

    handler = RetryHandler(config)
    return handler.execute_with_retry(func, on_retry)


class RetryContext:
    """Context manager for retry operations."""

    def __init__(
        self,
        max_attempts: int = 3,
        initial_delay: float = 5.0,
        max_delay: float = 300.0,
    ) -> None:
        """Initialize retry context."""
        self.config = RetryConfig(
            max_attempts=max_attempts,
            initial_delay=initial_delay,
            max_delay=max_delay,
        )
        self.handler = RetryHandler(self.config)
        self._success = False

    def __enter__(self) -> "RetryContext":
        """Enter context."""
        return self

    def __exit__(
        self,
        exc_type: Optional[type],
        exc_val: Optional[Exception],
        exc_tb: Any,
    ) -> bool:
        """Exit context, potentially suppressing retryable errors."""
        if exc_val is None:
            self._success = True
            return False

        # Check if we should retry
        if self.handler.should_retry(exc_val):
            return True  # Suppress exception for retry

        return False  # Let exception propagate

    @property
    def attempt(self) -> int:
        """Get current attempt number."""
        return self.handler.attempt

    @property
    def success(self) -> bool:
        """Check if operation succeeded."""
        return self._success

    def wait(self) -> None:
        """Wait before next retry."""
        self.handler.wait_before_retry()
