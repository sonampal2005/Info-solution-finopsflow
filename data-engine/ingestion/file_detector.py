"""
FinOpsFlow — Day 3 (Task 3): File Format Detection & Validation.

Detects and validates supported billing file extensions (.csv, .parquet)
and rejects unsupported formats before ingestion begins.
"""

from pathlib import Path


SUPPORTED_FORMATS: dict[str, str] = {
    ".csv": "csv",
    ".parquet": "parquet",
}


class UnsupportedFileFormatError(ValueError):
    """Raised when a file has an unsupported or missing extension."""


def detect_file_format(file_path: str | Path, check_exists: bool = False) -> str:
    """
    Detect and validate the billing file format from its extension.

    Args:
        file_path: Path to the candidate billing file.
        check_exists: If True, verify the file exists on disk before returning.

    Returns:
        Normalized format string: 'csv' or 'parquet'.

    Raises:
        FileNotFoundError: If check_exists=True and the file does not exist.
        UnsupportedFileFormatError: If extension is missing or unsupported.
    """
    path = Path(file_path)
    if check_exists and (not path.exists() or not path.is_file()):
        raise FileNotFoundError(f"Billing file not found: {path}")

    ext = path.suffix.lower()
    if ext not in SUPPORTED_FORMATS:
        ext_display = ext if ext else "<none>"
        supported_list = ", ".join(sorted(SUPPORTED_FORMATS))
        raise UnsupportedFileFormatError(
            f"Unsupported file format '{ext_display}' for '{path.name}'. "
            f"Supported extensions: {supported_list}"
        )

    return SUPPORTED_FORMATS[ext]


def is_supported_format(file_path: str | Path) -> bool:
    """Return True if file_path has a supported billing format extension."""
    try:
        detect_file_format(file_path, check_exists=False)
        return True
    except UnsupportedFileFormatError:
        return False
