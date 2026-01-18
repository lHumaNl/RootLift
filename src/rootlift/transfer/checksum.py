"""Checksum calculation and verification."""

import hashlib
from pathlib import Path
from typing import BinaryIO, Optional

from rootlift.config.models import ChecksumType
from rootlift.exceptions import ChecksumMismatchError


# Buffer size for reading files
CHUNK_SIZE = 8192


class ChecksumValidator:
    """Validates file integrity using checksums."""

    def __init__(self, algorithm: ChecksumType = ChecksumType.SHA256) -> None:
        """
        Initialize validator.

        Args:
            algorithm: Checksum algorithm to use
        """
        self.algorithm = algorithm

    def compute_file_checksum(self, file_path: Path) -> str:
        """
        Compute checksum of local file.

        Args:
            file_path: Path to file

        Returns:
            Checksum string with algorithm prefix
        """
        if self.algorithm == ChecksumType.NONE:
            return ""

        hasher = self._get_hasher()

        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(CHUNK_SIZE), b""):
                hasher.update(chunk)

        return f"{self.algorithm.value}:{hasher.hexdigest()}"

    def compute_stream_checksum(self, stream: BinaryIO) -> str:
        """
        Compute checksum from stream.

        Args:
            stream: Binary stream

        Returns:
            Checksum string with algorithm prefix
        """
        if self.algorithm == ChecksumType.NONE:
            return ""

        hasher = self._get_hasher()

        for chunk in iter(lambda: stream.read(CHUNK_SIZE), b""):
            hasher.update(chunk)

        return f"{self.algorithm.value}:{hasher.hexdigest()}"

    def compute_bytes_checksum(self, data: bytes) -> str:
        """
        Compute checksum of bytes.

        Args:
            data: Bytes to hash

        Returns:
            Checksum string with algorithm prefix
        """
        if self.algorithm == ChecksumType.NONE:
            return ""

        hasher = self._get_hasher()
        hasher.update(data)

        return f"{self.algorithm.value}:{hasher.hexdigest()}"

    def verify(
        self,
        local_path: Path,
        expected_checksum: str,
    ) -> bool:
        """
        Verify file checksum matches expected.

        Args:
            local_path: Path to local file
            expected_checksum: Expected checksum string

        Returns:
            True if match

        Raises:
            ChecksumMismatchError: If checksums don't match
        """
        if self.algorithm == ChecksumType.NONE or not expected_checksum:
            return True

        actual_checksum = self.compute_file_checksum(local_path)

        # Normalize both checksums for comparison
        expected_normalized = self._normalize_checksum(expected_checksum)
        actual_normalized = self._normalize_checksum(actual_checksum)

        if expected_normalized != actual_normalized:
            raise ChecksumMismatchError(
                f"Checksum mismatch for {local_path}",
                details={
                    "file": str(local_path),
                    "expected": expected_checksum,
                    "actual": actual_checksum,
                    "algorithm": self.algorithm.value,
                },
            )

        return True

    def _get_hasher(self) -> "hashlib._Hash":
        """Get appropriate hash object."""
        if self.algorithm == ChecksumType.MD5:
            return hashlib.md5()
        elif self.algorithm == ChecksumType.SHA256:
            return hashlib.sha256()
        elif self.algorithm == ChecksumType.SHA512:
            return hashlib.sha512()
        else:
            return hashlib.sha256()  # Default

    @staticmethod
    def _normalize_checksum(checksum: str) -> str:
        """Normalize checksum string for comparison."""
        # Remove algorithm prefix if present
        if ":" in checksum:
            checksum = checksum.split(":", 1)[1]
        return checksum.lower().strip()


def compute_checksum(
    file_path: Path,
    algorithm: ChecksumType = ChecksumType.SHA256,
) -> str:
    """
    Convenience function to compute file checksum.

    Args:
        file_path: Path to file
        algorithm: Hash algorithm

    Returns:
        Checksum string with algorithm prefix
    """
    validator = ChecksumValidator(algorithm)
    return validator.compute_file_checksum(file_path)


def verify_checksum(
    local_path: Path,
    expected_checksum: str,
    algorithm: ChecksumType = ChecksumType.SHA256,
) -> bool:
    """
    Convenience function to verify file checksum.

    Args:
        local_path: Path to local file
        expected_checksum: Expected checksum
        algorithm: Hash algorithm

    Returns:
        True if match

    Raises:
        ChecksumMismatchError: If mismatch
    """
    validator = ChecksumValidator(algorithm)
    return validator.verify(local_path, expected_checksum)


def parse_checksum_string(checksum_str: str) -> tuple[str, str]:
    """
    Parse checksum string into algorithm and hash.

    Args:
        checksum_str: String like "sha256:abc123..."

    Returns:
        Tuple of (algorithm, hash)
    """
    if ":" in checksum_str:
        parts = checksum_str.split(":", 1)
        return parts[0].lower(), parts[1]
    # Default to sha256 if no prefix
    return "sha256", checksum_str
