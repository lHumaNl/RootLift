"""Webhook notification implementation."""

import json
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

import httpx

from rootlift.logging.handlers import get_logger


class WebhookEvent(str, Enum):
    """Webhook event types."""

    JOB_STARTED = "job_started"
    JOB_COMPLETE = "job_complete"
    JOB_FAILED = "job_failed"
    TRANSFER_STARTED = "transfer_started"
    TRANSFER_COMPLETE = "transfer_complete"
    TRANSFER_FAILED = "transfer_failed"


@dataclass
class WebhookConfig:
    """Webhook configuration."""

    url: str
    events: List[WebhookEvent] = field(default_factory=list)
    headers: Dict[str, str] = field(default_factory=dict)
    timeout: int = 30
    retry_count: int = 3
    include_details: bool = True


@dataclass
class WebhookPayload:
    """Webhook payload data."""

    event: WebhookEvent
    timestamp: str
    job_name: Optional[str] = None
    host: Optional[str] = None
    remote_path: Optional[str] = None
    local_path: Optional[str] = None
    success: Optional[bool] = None
    error: Optional[str] = None
    bytes_transferred: Optional[int] = None
    duration_seconds: Optional[float] = None
    details: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        data = {
            "event": self.event.value,
            "timestamp": self.timestamp,
        }

        if self.job_name:
            data["job_name"] = self.job_name
        if self.host:
            data["host"] = self.host
        if self.remote_path:
            data["remote_path"] = self.remote_path
        if self.local_path:
            data["local_path"] = self.local_path
        if self.success is not None:
            data["success"] = self.success
        if self.error:
            data["error"] = self.error
        if self.bytes_transferred is not None:
            data["bytes_transferred"] = self.bytes_transferred
        if self.duration_seconds is not None:
            data["duration_seconds"] = self.duration_seconds
        if self.details:
            data["details"] = self.details

        return data


class WebhookNotifier:
    """Send notifications via webhook."""

    def __init__(self, config: WebhookConfig) -> None:
        """
        Initialize webhook notifier.

        Args:
            config: Webhook configuration
        """
        self.config = config
        self.logger = get_logger("notifications.webhook")

    def should_notify(self, event: WebhookEvent) -> bool:
        """Check if event should trigger notification."""
        if not self.config.events:
            return True  # Notify all events if none specified
        return event in self.config.events

    def notify(self, payload: WebhookPayload) -> bool:
        """
        Send webhook notification.

        Args:
            payload: Notification payload

        Returns:
            True if notification was sent successfully
        """
        if not self.should_notify(payload.event):
            return True

        data = payload.to_dict()

        for attempt in range(self.config.retry_count):
            try:
                response = httpx.post(
                    self.config.url,
                    json=data,
                    headers={
                        "Content-Type": "application/json",
                        "User-Agent": "RootLift/1.0",
                        **self.config.headers,
                    },
                    timeout=self.config.timeout,
                )

                if response.status_code >= 200 and response.status_code < 300:
                    self.logger.debug(
                        f"Webhook notification sent: {payload.event.value}"
                    )
                    return True

                self.logger.warning(
                    f"Webhook returned status {response.status_code}: "
                    f"{response.text[:200]}"
                )

            except httpx.TimeoutException:
                self.logger.warning(
                    f"Webhook timeout (attempt {attempt + 1}/{self.config.retry_count})"
                )

            except httpx.RequestError as e:
                self.logger.warning(
                    f"Webhook request error (attempt {attempt + 1}/{self.config.retry_count}): {e}"
                )

            except Exception as e:
                self.logger.error(f"Webhook error: {e}")
                break

        self.logger.error(
            f"Failed to send webhook notification after {self.config.retry_count} attempts"
        )
        return False

    def notify_job_started(
        self,
        job_name: str,
        details: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """Send job started notification."""
        payload = WebhookPayload(
            event=WebhookEvent.JOB_STARTED,
            timestamp=datetime.utcnow().isoformat() + "Z",
            job_name=job_name,
            details=details or {},
        )
        return self.notify(payload)

    def notify_job_complete(
        self,
        job_name: str,
        success: bool,
        duration_seconds: float,
        bytes_transferred: int = 0,
        error: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """Send job complete/failed notification."""
        event = WebhookEvent.JOB_COMPLETE if success else WebhookEvent.JOB_FAILED

        payload = WebhookPayload(
            event=event,
            timestamp=datetime.utcnow().isoformat() + "Z",
            job_name=job_name,
            success=success,
            duration_seconds=duration_seconds,
            bytes_transferred=bytes_transferred,
            error=error,
            details=details or {},
        )
        return self.notify(payload)

    def notify_transfer_started(
        self,
        host: str,
        remote_path: str,
        local_path: str,
    ) -> bool:
        """Send transfer started notification."""
        payload = WebhookPayload(
            event=WebhookEvent.TRANSFER_STARTED,
            timestamp=datetime.utcnow().isoformat() + "Z",
            host=host,
            remote_path=remote_path,
            local_path=local_path,
        )
        return self.notify(payload)

    def notify_transfer_complete(
        self,
        host: str,
        remote_path: str,
        local_path: str,
        success: bool,
        bytes_transferred: int = 0,
        error: Optional[str] = None,
    ) -> bool:
        """Send transfer complete/failed notification."""
        event = WebhookEvent.TRANSFER_COMPLETE if success else WebhookEvent.TRANSFER_FAILED

        payload = WebhookPayload(
            event=event,
            timestamp=datetime.utcnow().isoformat() + "Z",
            host=host,
            remote_path=remote_path,
            local_path=local_path,
            success=success,
            bytes_transferred=bytes_transferred,
            error=error,
        )
        return self.notify(payload)


class NotificationManager:
    """Manage multiple notification channels."""

    def __init__(self) -> None:
        """Initialize notification manager."""
        self.notifiers: List[WebhookNotifier] = []
        self.logger = get_logger("notifications")

    def add_webhook(self, config: WebhookConfig) -> None:
        """Add a webhook notifier."""
        self.notifiers.append(WebhookNotifier(config))

    def configure_from_dict(self, config: Dict[str, Any]) -> None:
        """
        Configure notifiers from configuration dict.

        Args:
            config: Notifications configuration section
        """
        # Webhook configuration
        webhook_config = config.get("webhook")
        if webhook_config:
            events = []
            for event_name in webhook_config.get("events", []):
                try:
                    events.append(WebhookEvent(event_name))
                except ValueError:
                    self.logger.warning(f"Unknown webhook event: {event_name}")

            wh_config = WebhookConfig(
                url=webhook_config["url"],
                events=events,
                headers=webhook_config.get("headers", {}),
                timeout=webhook_config.get("timeout", 30),
                retry_count=webhook_config.get("retry_count", 3),
                include_details=webhook_config.get("include_details", True),
            )
            self.add_webhook(wh_config)

    def notify_all(self, payload: WebhookPayload) -> None:
        """Send notification to all configured notifiers."""
        for notifier in self.notifiers:
            try:
                notifier.notify(payload)
            except Exception as e:
                self.logger.error(f"Notification error: {e}")

    def notify_job_started(
        self,
        job_name: str,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Send job started notification to all notifiers."""
        for notifier in self.notifiers:
            notifier.notify_job_started(job_name, details)

    def notify_job_complete(
        self,
        job_name: str,
        success: bool,
        duration_seconds: float,
        bytes_transferred: int = 0,
        error: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Send job complete notification to all notifiers."""
        for notifier in self.notifiers:
            notifier.notify_job_complete(
                job_name=job_name,
                success=success,
                duration_seconds=duration_seconds,
                bytes_transferred=bytes_transferred,
                error=error,
                details=details,
            )
