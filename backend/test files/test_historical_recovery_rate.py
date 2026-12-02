"""
Official Test Suite for Historical Sugar Recovery Rate Knowledge Base
Verifies integration against Sakthi Sugars Annual Report (Sugar_Data.xlsx).
"""

import sys
import zipfile
import xml.etree.ElementTree as ET
import os
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

_BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from database import create_db_engine, create_postgres_engine
from history.chat_history import ChatHistoryService
from llm.qwen_service import QwenService
from orchestrator.orchestrator import AIOrchestrator
from orchestrator.question_understanding import QuestionUnderstandingService
from schema.schema_service import SchemaService
from sql.answer_generator import AnswerGenerator
from sql.executor import SQLExecutor
from sql.generator import SQLGenerator
from validation.sql_validator import SQLValidator
from business.knowledge import (
    BUSINESS_DOMAINS,
    HISTORICAL_SUGAR_RECOVERY_RATE_DATA,
    is_recovery_rate_question,
    get_recovery_rate_data,
)

_sugar_data_path = Path(
    os.getenv(
        "SAKTHI_SUGAR_DATA_PATH",
        str(Path.home() / "Desktop" / "Sugar_Data.xlsx"),
    )
).expanduser()
SUGAR_DATA_PATH = (
    _sugar_data_path
    if _sugar_data_path.is_absolute()
    else _BACKEND_DIR / _sugar_data_path
)


def verify_original_excel_file():
    """Verify stored values directly against original Sugar_Data.xlsx file."""
    print(f"\n[STEP 1] Verifying against original Excel file: {SUGAR_DATA_PATH}...", flush=True)
    
    excel_values = {}
    with zipfile.ZipFile(SUGAR_DATA_PATH, "r") as z:
        shared_strings = []
        if "xl/sharedStrings.xml" in z.namelist():
            tree = ET.fromstring(z.read("xl/sharedStrings.xml"))
            for si in tree.findall("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}si"):
                texts = [t.text for t in si.iter("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t") if t.text]
                shared_strings.append("".join(texts))
        
        sheet_tree = ET.fromstring(z.read("xl/worksheets/sheet1.xml"))
        for row in sheet_tree.findall("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}sheetData/{http://schemas.openxmlformats.org/spreadsheetml/2006/main}row"):
            cells = {}
            for c in row.findall("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}c"):
                r_ref = c.attrib.get("r", "")
                t_type = c.attrib.get("t")
                v_elem = c.find("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}v")
                val = v_elem.text if v_elem is not None else None
                if t_type == "s" and val is not None:
                    val = shared_strings[int(val)]
                col_letter = "".join(filter(str.isalpha, r_ref))
                cells[col_letter] = val
            
            year_val = cells.get("A")
            rec_val = cells.get("D")
            if year_val and year_val.isdigit() and int(year_val) in [2021, 2022, 2023, 2024, 2025]:
                excel_values[int(year_val)] = round(float(rec_val), 2)

    print(f"Values extracted from Excel: {excel_values}")
    expected = {2021: 8.96, 2022: 9.34, 2023: 9.41, 2024: 8.96, 2025: 8.18}
    assert excel_values == expected, f"Excel values mismatch! Got {excel_values}, expected {expected}"
    print("✓ Excel values verified successfully against specification!")
    return excel_values


def verify_knowledge_base_entry():
    """Verify that Knowledge Base entry exists and has strict scope."""
    print("\n[STEP 2] Verifying Knowledge Base entry in BUSINESS_DOMAINS...")
    domain = BUSINESS_DOMAINS.get("historical_sugar_recovery_rate")
    assert domain is not None, "historical_sugar_recovery_rate domain not found in BUSINESS_DOMAINS!"
    assert domain["title"] == "Historical Sugar Recovery Rate — 2021 to 2025"
    assert domain["metric_unit"] == "%"
    
    # Verify strict scope: no other annual report metrics
    for col in domain.get("common_columns", []):
        assert col.lower() not in ["turnover", "profit", "depreciation", "dividend", "gross block"], f"Unrelated column {col} in KB!"

    kb_data = {item["Year"]: item["RecoveryRate"] for item in domain["historical_data"]}
    expected = {2021: 8.96, 2022: 9.34, 2023: 9.41, 2024: 8.96, 2025: 8.18}
    assert kb_data == expected, f"KB data mismatch! Got {kb_data}, expected {expected}"
    print("✓ Knowledge Base entry structure and strict scope verified!")


def test_comparison_question():
    """
    Test the primary required question:
    'Compare the sugar recovery rate from 2021 to 2025.'
    """
    print("\n[STEP 3] Testing primary prompt question: 'Compare the sugar recovery rate from 2021 to 2025.'...")
    db_engine = create_db_engine()
    pg_engine = create_postgres_engine()
    qwen = QwenService()
    schema_svc = SchemaService(engine=db_engine)
    q_und = QuestionUnderstandingService(qwen_service=qwen)
    sql_gen = SQLGenerator(qwen_service=qwen)
    sql_val = SQLValidator()
    sql_exec = SQLExecutor(engine=db_engine)
    ans_gen = AnswerGenerator(qwen_service=qwen)
    history_svc = ChatHistoryService(engine=pg_engine)

    orch = AIOrchestrator(
        schema_service=schema_svc,
        qwen_service=qwen,
        sql_generator=sql_gen,
        sql_validator=sql_val,
        sql_executor=sql_exec,
        chat_history_service=history_svc,
        question_understanding_service=q_und,
        answer_generator=ans_gen,
    )

    res = orch.process_question("Compare the sugar recovery rate from 2021 to 2025.")
    
    # 1. Status & SQL
    assert res.get("status") == "success", "Response status is not success!"
    assert res.get("success") is True, "Success flag is not True!"
    assert res.get("sql") is None, "SQL should be None for Knowledge Base query!"
    
    # 2. Row count and data points
    data = res.get("data", [])
    assert len(data) == 5, f"Expected 5 data points, got {len(data)}"
    data_dict = {d["Year"]: d["RecoveryRate"] for d in data}
    assert data_dict == {2021: 8.96, 2022: 9.34, 2023: 9.41, 2024: 8.96, 2025: 8.18}, f"Data points mismatch: {data_dict}"

    # 3. Answer content verification
    answer = res.get("answer", "")
    print(f"Assistant Answer:\n{answer}")

    for rate_str in ["8.96", "9.34", "9.41", "8.18"]:
        assert rate_str in answer, f"Expected rate {rate_str} not found in answer!"

    assert "2023" in answer, "Year 2023 missing from answer!"
    assert "2025" in answer, "Year 2025 missing from answer!"

    # 4. Strict scope verification: No unrelated columns
    unrelated_terms = ["turnover", "profit before", "depreciation", "equity dividend", "gross block"]
    for term in unrelated_terms:
        assert term not in answer.lower(), f"Unrelated annual report metric '{term}' found in answer!"

    # 5. Visualization verification
    viz = res.get("visualization")
    assert viz is not None, "Visualization should be present!"
    assert viz.get("unit") == "%", f"Visualization unit should be %, got {viz.get('unit')}"
    assert viz.get("xKey") == "Year", f"Visualization xKey should be Year, got {viz.get('xKey')}"
    assert viz.get("yKey") == "RecoveryRate", f"Visualization yKey should be RecoveryRate, got {viz.get('yKey')}"
    assert viz.get("highlightMaxMin") is True, "highlightMaxMin should be True!"
    assert len(viz.get("data", [])) == 5, "Visualization should have 5 data points!"

    print("\n✓ Primary comparison question PASSED all verification criteria!")


if __name__ == "__main__":
    verify_original_excel_file()
    verify_knowledge_base_entry()
    test_comparison_question()
    print("\n" + "=" * 60)
    print("ALL HISTORICAL SUGAR RECOVERY RATE TESTS PASSED!")
    print("=" * 60)
