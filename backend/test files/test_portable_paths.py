import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

_BACKEND_DIR = str(Path(__file__).resolve().parent.parent)
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from schema.excel_metadata_service import BACKEND_ROOT, _resolve_excel_path


class TestPortableMetadataPaths(unittest.TestCase):
    def test_relative_workbook_path_is_anchored_to_backend_root(self):
        with patch.dict(
            os.environ,
            {"SAKTHI_SCHEMA_METADATA_PATH": "schema/Table_Column_Description.xlsx"},
            clear=True,
        ):
            resolved = _resolve_excel_path()

        self.assertEqual(
            resolved,
            BACKEND_ROOT / "schema" / "Table_Column_Description.xlsx",
        )

    def test_absolute_workbook_path_is_preserved(self):
        configured_path = Path(tempfile.gettempdir()) / "metadata.xlsx"
        with patch.dict(os.environ, {}, clear=True):
            resolved = _resolve_excel_path(configured_path)

        self.assertEqual(resolved, configured_path)


if __name__ == "__main__":
    unittest.main()
