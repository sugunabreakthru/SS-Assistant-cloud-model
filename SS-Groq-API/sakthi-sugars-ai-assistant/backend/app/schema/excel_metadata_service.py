"""
Excel Metadata Service for Sakthi Sugars AI Assistant.
Dynamically loads and caches table and column descriptions from the optional
Table_Column_Description.xlsx workbook.
Provides authoritative column descriptions, data types, remarks, and business rules.
"""

import logging
import os
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger(__name__)

BACKEND_ROOT = Path(__file__).resolve().parents[2]


def _resolve_excel_path(excel_path: str | os.PathLike[str] | None = None) -> Path:
    configured_path = excel_path or os.getenv("SAKTHI_SCHEMA_METADATA_PATH")
    path = (
        Path(configured_path).expanduser()
        if configured_path
        else Path.home() / "Downloads" / "Table_Column_Description.xlsx"
    )
    return path if path.is_absolute() else BACKEND_ROOT / path


EXCEL_PATH = _resolve_excel_path()

TABLE_SHEET_MAPPING = {
    "mis_cms_registration": "MIS_CANE_REGISTRATION",
    "dbo.mis_cms_registration": "MIS_CANE_REGISTRATION",
    "mis_cane_registration": "MIS_CANE_REGISTRATION",
    "mis_cms_weighment": "mis_cms_weighment",
    "dbo.mis_cms_weighment": "mis_cms_weighment",
    "mis_cms_target_data": "MIS_CMS_Target_data",
    "dbo.mis_cms_target_data": "MIS_CMS_Target_data",
    "mis_cms_cane_divertion": "MIS_CMS_Cane_Divertion",
    "dbo.mis_cms_cane_divertion": "MIS_CMS_Cane_Divertion",
    "mis_rainfall_data": "MIS_Rainfall_data",
    "dbo.mis_rainfall_data": "MIS_Rainfall_data",
    "mis_cms_plot_disposalextent": "MIS_CMS_Plot_DisposalExtent",
    "dbo.mis_cms_plot_disposalextent": "MIS_CMS_Plot_DisposalExtent",
    "mis_cms_parameterm": "MIS_CMS_ParameterM",
    "dbo.mis_cms_parameterm": "MIS_CMS_ParameterM",
    "mis_cms_setts_supply_receipt": "MIS_CMS_Setts_Supply_Receipt",
    "dbo.mis_cms_setts_supply_receipt": "MIS_CMS_Setts_Supply_Receipt",
    "mis_cms_farmer_count_data1": "MIS_CMS_FARMER_COUNT_DATA1",
    "dbo.mis_cms_farmer_count_data1": "MIS_CMS_FARMER_COUNT_DATA1",
    "mis_cms_farmer_count": "MIS_CMS_FARMER_COUNT_DATA1",
}


class ExcelMetadataService:
    def __init__(self, excel_path: str | os.PathLike[str] | None = None):
        self.excel_path = _resolve_excel_path(excel_path)
        self._cache: dict[str, dict[str, Any]] = {}
        self._loaded: bool = False
        self._load_metadata()

    def _load_metadata(self) -> None:
        if self._loaded or not self.excel_path.is_file():
            return

        try:
            with zipfile.ZipFile(self.excel_path, "r") as z:
                # 1. Shared Strings
                shared_strings = []
                if "xl/sharedStrings.xml" in z.namelist():
                    ss_root = ET.fromstring(z.read("xl/sharedStrings.xml"))
                    for si in ss_root.findall("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}si"):
                        t = si.find("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t")
                        if t is not None and t.text:
                            shared_strings.append(t.text)
                        else:
                            parts = [
                                r.find("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t").text
                                for r in si.findall("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}r")
                                if r.find("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t") is not None
                                and r.find("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t").text
                            ]
                            shared_strings.append("".join(parts))

                # 2. Sheet relationships
                wb_xml = z.read("xl/workbook.xml")
                root = ET.fromstring(wb_xml)
                ns = {"main": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
                sheets = root.find("main:sheets", ns)

                rels_xml = z.read("xl/_rels/workbook.xml.rels")
                rels_root = ET.fromstring(rels_xml)
                rel_map = {}
                for rel in rels_root.findall("{http://schemas.openxmlformats.org/package/2006/relationships}Relationship"):
                    rel_map[rel.attrib["Id"]] = rel.attrib["Target"]

                # 3. Parse each sheet
                for s in sheets:
                    s_name = s.attrib.get("name")
                    r_id = s.attrib.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
                    target_path = "xl/" + rel_map[r_id]
                    sheet_root = ET.fromstring(z.read(target_path))
                    rows = sheet_root.findall(
                        "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}sheetData/{http://schemas.openxmlformats.org/spreadsheetml/2006/main}row"
                    )

                    sheet_records: list[list[str]] = []
                    for r in rows:
                        row_vals = []
                        for c in r.findall("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}c"):
                            v = c.find("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}v")
                            if v is not None and v.text:
                                if c.attrib.get("t") == "s":
                                    idx = int(v.text)
                                    row_vals.append(shared_strings[idx] if idx < len(shared_strings) else "")
                                else:
                                    row_vals.append(v.text)
                            else:
                                row_vals.append("")
                        sheet_records.append(row_vals)

                    # Build column dictionary
                    if len(sheet_records) > 1:
                        headers = [h.strip().upper() for h in sheet_records[0]]
                        col_idx = headers.index("COLUMN_NAME") if "COLUMN_NAME" in headers else 0
                        type_idx = headers.index("TYPE") if "TYPE" in headers else 1
                        desc_idx = headers.index("COLUMN DESCRIPTION") if "COLUMN DESCRIPTION" in headers else -1
                        rem_idx = headers.index("REMARKS") if "REMARKS" in headers else -1

                        columns_dict = {}
                        for r in sheet_records[1:]:
                            if not r or not r[col_idx].strip():
                                continue
                            c_name = r[col_idx].strip()
                            c_type = r[type_idx].strip() if type_idx < len(r) else ""
                            c_desc = r[desc_idx].strip() if desc_idx != -1 and desc_idx < len(r) else ""
                            c_rem = r[rem_idx].strip() if rem_idx != -1 and rem_idx < len(r) else ""

                            columns_dict[c_name.lower()] = {
                                "name": c_name,
                                "type": c_type,
                                "description": c_desc,
                                "remarks": c_rem,
                            }
                        self._cache[s_name.lower()] = columns_dict

            self._loaded = True
            logger.info(f"Successfully loaded metadata for {len(self._cache)} sheets from Excel.")
        except Exception as exc:
            logger.warning(f"Could not load metadata from {self.excel_path}: {exc}")

    def get_column_metadata(self, table_or_sheet_name: str, column_name: str) -> Optional[dict[str, Any]]:
        """Retrieve description, type, and remarks for a specific table column."""
        sheet_key = TABLE_SHEET_MAPPING.get(table_or_sheet_name.lower(), table_or_sheet_name.lower()).lower()
        sheet_cols = self._cache.get(sheet_key, {})
        return sheet_cols.get(column_name.lower())

    def get_table_columns(self, table_or_sheet_name: str) -> dict[str, dict[str, Any]]:
        """Retrieve all documented columns for a table/sheet."""
        sheet_key = TABLE_SHEET_MAPPING.get(table_or_sheet_name.lower(), table_or_sheet_name.lower()).lower()
        return self._cache.get(sheet_key, {})

    def format_schema_documentation(self, table_or_sheet_name: str) -> str:
        """Format authoritative documentation string for prompts."""
        cols = self.get_table_columns(table_or_sheet_name)
        if not cols:
            return ""

        lines = [f"Verified Table & Column Descriptions for {table_or_sheet_name}:"]
        for col_name, meta in cols.items():
            name = meta["name"]
            c_type = meta["type"]
            desc = meta["description"]
            rem = meta["remarks"]
            extra = f" ({desc})" if desc else ""
            if rem:
                extra += f" [Note: {rem}]"
            lines.append(f" - {name} ({c_type}){extra}")
        return "\n".join(lines)


excel_metadata_service = ExcelMetadataService()

