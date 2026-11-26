"""Compatibility exports for Excel-backed schema metadata."""

from app.schema.excel_metadata_service import (
    BACKEND_ROOT,
    EXCEL_PATH,
    ExcelMetadataService,
    TABLE_SHEET_MAPPING,
    _resolve_excel_path,
    excel_metadata_service,
)

__all__ = [
    "BACKEND_ROOT",
    "EXCEL_PATH",
    "ExcelMetadataService",
    "TABLE_SHEET_MAPPING",
    "_resolve_excel_path",
    "excel_metadata_service",
]
