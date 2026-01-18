"""Backend selection logic."""

import platform
from typing import Optional, Type

from rootlift.backends.base import BaseBackend
from rootlift.backends.paramiko_backend import ParamikoBackend
from rootlift.backends.rsync_backend import RsyncBackend
from rootlift.config.models import BackendType
from rootlift.exceptions import BackendUnavailableError
from rootlift.utils.helpers import is_windows


class BackendSelector:
    """Selects the optimal backend for the current environment."""

    # Registered backends
    _backends = {
        "paramiko": ParamikoBackend,
        "rsync": RsyncBackend,
    }

    @classmethod
    def register_backend(cls, name: str, backend_class: Type[BaseBackend]) -> None:
        """Register a custom backend."""
        cls._backends[name] = backend_class

    @classmethod
    def get_backend_class(cls, backend_type: BackendType) -> Type[BaseBackend]:
        """
        Get the appropriate backend class.

        Args:
            backend_type: Requested backend type

        Returns:
            Backend class

        Raises:
            BackendUnavailableError: If requested backend is not available
        """
        if backend_type == BackendType.AUTO:
            return cls._auto_select()

        if backend_type == BackendType.RSYNC:
            if not RsyncBackend.is_available():
                raise BackendUnavailableError(
                    "rsync backend requested but rsync is not available. "
                    "Install rsync or use 'auto' backend selection.",
                    details={"requested": "rsync", "platform": platform.system()},
                )
            return RsyncBackend

        if backend_type == BackendType.PARAMIKO:
            return ParamikoBackend

        # Custom backend
        backend_name = backend_type.value if hasattr(backend_type, 'value') else str(backend_type)
        if backend_name in cls._backends:
            return cls._backends[backend_name]

        raise BackendUnavailableError(
            f"Unknown backend: {backend_name}",
            details={"requested": backend_name, "available": list(cls._backends.keys())},
        )

    @classmethod
    def _auto_select(cls) -> Type[BaseBackend]:
        """
        Auto-select backend based on platform and availability.

        Decision matrix:
        - Windows: Always Paramiko (rsync not natively available)
        - Linux/macOS with rsync: Rsync (better performance)
        - Linux/macOS without rsync: Paramiko (fallback)
        """
        if is_windows():
            return ParamikoBackend

        if RsyncBackend.is_available():
            return RsyncBackend

        return ParamikoBackend

    @classmethod
    def get_available_backends(cls) -> list[str]:
        """Get list of available backend names."""
        available = ["paramiko"]  # Always available

        if RsyncBackend.is_available():
            available.append("rsync")

        return available

    @classmethod
    def get_recommended_backend(cls) -> str:
        """Get recommended backend for current platform."""
        backend_class = cls._auto_select()
        return backend_class.name


def select_backend(
    backend_type: BackendType = BackendType.AUTO,
    **kwargs,
) -> BaseBackend:
    """
    Select and instantiate appropriate backend.

    Args:
        backend_type: Requested backend type
        **kwargs: Backend initialization parameters

    Returns:
        Instantiated backend
    """
    backend_class = BackendSelector.get_backend_class(backend_type)
    return backend_class(**kwargs)


def get_backend_info() -> dict:
    """Get information about available backends."""
    return {
        "platform": platform.system(),
        "available": BackendSelector.get_available_backends(),
        "recommended": BackendSelector.get_recommended_backend(),
        "rsync_available": RsyncBackend.is_available(),
    }
