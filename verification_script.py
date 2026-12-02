"""
Verification Document Automation Script for Sakthi Sugars AI Assistant
======================================================================
This script:
1. Initializes/maintains 'verification document.xlsx' from 'Questions for Prompting 1.xlsx'.
2. Creates the 4 required columns immediately after 'Questions':
   - system generated query
   - actual query
   - status
   - latency
3. Queries the Sakthi Sugars AI Assistant API (or direct orchestrator).
4. Records the system generated SQL query, status, and latency time into 'verification document.xlsx'.
5. Preserves existing user remarks, notes, and actual query annotations.
6. Provides CLI options: --ask, --run-all, --sheet, --interactive, --init, --stats.
"""

import os
import sys
import time
import re
import argparse
import logging
from pathlib import Path
from typing import Optional, Dict, Any, Tuple

import requests
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("verification_doc")

# Default file paths
DEFAULT_SOURCE_PATH = Path(r"C:\Users\abcom\Desktop\Questions for Prompting 1.xlsx")
TARGET_FILENAME = os.getenv("VERIFICATION_DOCUMENT_NAME", "verification document_qwen_3.5_9b.xlsx")
PRIMARY_TARGET_PATH = Path(r"C:\Users\abcom\Desktop") / TARGET_FILENAME
WORKSPACE_TARGET_PATH = Path(__file__).resolve().parent / "verification documents" / TARGET_FILENAME
DEFAULT_API_URL = "http://127.0.0.1:8000/api/chat"

# Styling constants
HEADER_FILL = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")  # Slate-800
HEADER_FONT = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
CELL_FONT = Font(name="Segoe UI", size=10)
BOLD_FONT = Font(name="Segoe UI", size=10, bold=True)
SQL_FONT = Font(name="Consolas", size=9.5)
STATUS_SUCCESS_FILL = PatternFill(start_color="E6F4EA", end_color="E6F4EA", fill_type="solid")  # Soft Green
STATUS_ERROR_FILL = PatternFill(start_color="FCE8E6", end_color="FCE8E6", fill_type="solid")    # Soft Red
STATUS_CLARIF_FILL = PatternFill(start_color="FEF7E0", end_color="FEF7E0", fill_type="solid")  # Soft Yellow

THIN_BORDER = Border(
    left=Side(style="thin", color="E2E8F0"),
    right=Side(style="thin", color="E2E8F0"),
    top=Side(style="thin", color="E2E8F0"),
    bottom=Side(style="thin", color="E2E8F0"),
)

REQUIRED_NEW_COLUMNS = [
    "system generated query",
    "actual query",
    "status",
    "latency",
]


def normalize_text(text: Optional[str]) -> str:
    """Normalize text for consistent comparison (case-insensitive, whitespace collapsed)."""
    if not text:
        return ""
    text = str(text).strip().lower()
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"[^\w\s]", "", text)
    return text


def load_or_create_workbook(
    source_path: Path = DEFAULT_SOURCE_PATH,
    target_path: Path = PRIMARY_TARGET_PATH,
) -> openpyxl.Workbook:
    """
    Creates or updates the verification document workbook based on the source file.
    Preserves all existing user remarks, notes, and previous results.
    """
    if not source_path.exists():
        raise FileNotFoundError(f"Source file not found at: {source_path}")

    logger.info(f"Loading source questions from: {source_path}")
    src_wb = openpyxl.load_workbook(source_path)

    # Check if target already exists to preserve user remarks/annotations
    existing_data: Dict[str, Dict[str, Dict[str, Any]]] = {}
    if target_path.exists():
        logger.info(f"Target file already exists. Reading existing remarks/queries: {target_path}")
        try:
            target_wb = openpyxl.load_workbook(target_path, data_only=True)
            for sname in target_wb.sheetnames:
                ws_ex = target_wb[sname]
                existing_data[sname] = {}
                headers = [ws_ex.cell(1, c).value for c in range(1, ws_ex.max_column + 1)]
                q_col_idx = 2
                for idx, h in enumerate(headers, 1):
                    if h and "question" in str(h).lower():
                        q_col_idx = idx
                        break

                for r in range(2, ws_ex.max_row + 1):
                    q_val = ws_ex.cell(r, q_col_idx).value
                    if q_val:
                        norm_q = normalize_text(q_val)
                        row_dict = {
                            headers[c - 1]: ws_ex.cell(r, c).value
                            for c in range(1, ws_ex.max_column + 1)
                            if headers[c - 1]
                        }
                        existing_data[sname][norm_q] = row_dict
        except Exception as e:
            logger.warning(f"Could not read existing target data: {e}")

    # Build new workbook
    new_wb = openpyxl.Workbook()
    default_sheet = new_wb.active

    for sname in src_wb.sheetnames:
        src_ws = src_wb[sname]
        new_ws = new_wb.create_sheet(title=sname)

        # Read header row
        src_headers = [src_ws.cell(1, c).value for c in range(1, src_ws.max_column + 1)]
        # Filter out None from end
        while src_headers and src_headers[-1] is None:
            src_headers.pop()

        # Identify Questions column index (1-based)
        q_idx = 2
        for idx, h in enumerate(src_headers, 1):
            if h and "question" in str(h).lower():
                q_idx = idx
                break

        # Construct new headers: [#], [Questions], [4 new columns], [Remarks / other existing]
        before_q = src_headers[:q_idx]
        after_q_original = src_headers[q_idx:]

        # Filter out duplicate occurrences of our required columns if they were already in source
        remaining_original = [
            h for h in after_q_original
            if h and str(h).strip().lower() not in [c.lower() for c in REQUIRED_NEW_COLUMNS]
        ]
        if not remaining_original:
            remaining_original = ["Remarks"]
        elif "Remarks" not in remaining_original:
            remaining_original.append("Remarks")

        final_headers = before_q + REQUIRED_NEW_COLUMNS + remaining_original

        # Write header
        for col_idx, h_text in enumerate(final_headers, 1):
            cell = new_ws.cell(row=1, column=col_idx, value=h_text)
            cell.font = HEADER_FONT
            cell.fill = HEADER_FILL
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            cell.border = THIN_BORDER
        new_ws.row_dimensions[1].height = 28

        # Copy rows
        dst_row = 2
        for r in range(2, src_ws.max_row + 1):
            row_vals = [src_ws.cell(r, c).value for c in range(1, src_ws.max_column + 1)]
            q_val = src_ws.cell(r, q_idx).value
            num_val = src_ws.cell(r, 1).value

            # If empty row, preserve spacing
            if not q_val and not num_val:
                dst_row += 1
                continue

            norm_q = normalize_text(q_val)
            ex_row = existing_data.get(sname, {}).get(norm_q, {})

            for col_idx, h_name in enumerate(final_headers, 1):
                cell = new_ws.cell(row=dst_row, column=col_idx)
                cell.font = CELL_FONT
                cell.border = THIN_BORDER

                val = None
                # If question or number, copy from source
                if col_idx <= q_idx:
                    val = src_ws.cell(r, col_idx).value
                elif h_name in REQUIRED_NEW_COLUMNS:
                    # Check if already generated in existing target file
                    val = ex_row.get(h_name)
                else:
                    # Remarks or Notes: preserve from existing target or source
                    val = ex_row.get(h_name) or (src_ws.cell(r, col_idx).value if col_idx <= src_ws.max_column else None)

                cell.value = val

                # Cell formatting
                if h_name == "#":
                    cell.alignment = Alignment(horizontal="center", vertical="center")
                    cell.font = BOLD_FONT
                elif h_name == "Questions":
                    cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
                elif h_name in ["system generated query", "actual query"]:
                    cell.font = SQL_FONT
                    cell.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
                elif h_name == "status":
                    cell.alignment = Alignment(horizontal="center", vertical="center")
                    if str(val).lower() == "success":
                        cell.fill = STATUS_SUCCESS_FILL
                    elif str(val).lower() in ["execution_failed", "error", "validation_failed"]:
                        cell.fill = STATUS_ERROR_FILL
                    elif str(val).lower() == "clarification_needed":
                        cell.fill = STATUS_CLARIF_FILL
                elif h_name == "latency":
                    cell.alignment = Alignment(horizontal="center", vertical="center")
                else:
                    cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)

            new_ws.row_dimensions[dst_row].height = 24 if not cell.value or len(str(cell.value)) < 50 else None
            dst_row += 1

        # Adjust column widths
        col_width_map = {
            "#": 7,
            "Questions": 48,
            "system generated query": 65,
            "actual query": 60,
            "status": 18,
            "latency": 18,
            "Remarks": 25,
            "Notes 2": 25,
        }
        for col_idx, h_name in enumerate(final_headers, 1):
            col_letter = get_column_letter(col_idx)
            w = col_width_map.get(h_name, 20)
            new_ws.column_dimensions[col_letter].width = w

    # Remove initial blank sheet
    if default_sheet in new_wb.worksheets:
        new_wb.remove(default_sheet)

    return new_wb


def save_workbook_safely(
    wb: openpyxl.Workbook,
    target_path: Path = PRIMARY_TARGET_PATH,
    sync_workspace: bool = True,
) -> bool:
    """Saves workbook to target path and optionally copies to workspace."""
    success = False
    try:
        wb.save(target_path)
        logger.info(f"Saved verification document to: {target_path}")
        success = True
    except PermissionError:
        alt_path = target_path.with_name(f"{target_path.stem}_updated{target_path.suffix}")
        logger.warning(
            f"Permission denied writing to {target_path} (file may be open in Excel!). Saving to: {alt_path}"
        )
        try:
            wb.save(alt_path)
            logger.info(f"Saved alternate copy to: {alt_path}")
            success = True
        except Exception as e2:
            logger.error(f"Failed to save alternate file: {e2}")

    # Synchronize workspace copy
    if sync_workspace and WORKSPACE_TARGET_PATH != target_path:
        try:
            WORKSPACE_TARGET_PATH.parent.mkdir(parents=True, exist_ok=True)
            wb.save(WORKSPACE_TARGET_PATH)
            logger.info(f"Synchronized copy to workspace: {WORKSPACE_TARGET_PATH}")
        except Exception as e:
            logger.debug(f"Workspace sync note: {e}")

    # Auto-export CSV and HTML preview for instant viewing inside IDE / browser
    try:
        from export_views import export_views
        export_views(str(target_path))
    except Exception as e:
        logger.debug(f"Export views note: {e}")

    return success


def open_document_in_excel(target_path: Path = PRIMARY_TARGET_PATH):
    """Opens the verification document in the system default application (Microsoft Excel)."""
    p = target_path if target_path.exists() else WORKSPACE_TARGET_PATH
    if not p.exists():
        print(f"File not found: {p}")
        return
    try:
        print(f"Launching in Microsoft Excel: {p}")
        os.startfile(str(p))
    except Exception as e:
        print(f"Error launching file: {e}")


def ask_ai_assistant(
    question: str,
    api_url: str = DEFAULT_API_URL,
    timeout_sec: int = 45,
) -> Dict[str, Any]:
    """
    Sends question to Sakthi Sugars AI Assistant API and measures latency.
    Returns:
        {
            "status": str,            # 'success', 'execution_failed', 'clarification_needed', 'error'
            "sql": Optional[str],     # System generated SQL query
            "answer": Optional[str],  # Assistant textual answer
            "latency_ms": int,        # Latency in milliseconds
            "latency_str": str,       # Formatted latency: '3.47s (3469ms)'
            "error": Optional[str],
        }
    """
    payload = {"message": question.strip()}
    t_start = time.perf_counter()

    try:
        response = requests.post(api_url, json=payload, timeout=timeout_sec)
        elapsed_sec = time.perf_counter() - t_start
        elapsed_ms = int(elapsed_sec * 1000)

        if response.status_code == 200:
            data = response.json()
            status = data.get("status", "unknown")
            sql = data.get("sql")
            answer = data.get("answer")
            server_latency_ms = data.get("response_time_ms")
            final_ms = server_latency_ms if server_latency_ms else elapsed_ms
            latency_str = f"{final_ms / 1000.0:.2f}s ({final_ms}ms)"

            if not sql:
                if status == "clarification_needed":
                    sql = "N/A (Clarification Needed)"
                elif data.get("diagnostics", {}).get("stage") == "general_response":
                    sql = "N/A (General Response / Greeting)"

            return {
                "status": status,
                "sql": sql,
                "answer": answer,
                "latency_ms": final_ms,
                "latency_str": latency_str,
                "error": data.get("error"),
                "raw": data,
            }
        else:
            elapsed_ms = int((time.perf_counter() - t_start) * 1000)
            return {
                "status": "error",
                "sql": None,
                "answer": None,
                "latency_ms": elapsed_ms,
                "latency_str": f"{elapsed_ms / 1000.0:.2f}s ({elapsed_ms}ms)",
                "error": f"HTTP {response.status_code}: {response.text[:200]}",
            }
    except requests.exceptions.ConnectionError:
        elapsed_ms = int((time.perf_counter() - t_start) * 1000)
        return {
            "status": "error",
            "sql": None,
            "answer": None,
            "latency_ms": elapsed_ms,
            "latency_str": f"{elapsed_ms / 1000.0:.2f}s ({elapsed_ms}ms)",
            "error": f"Cannot connect to AI assistant at {api_url}. Is uvicorn running?",
        }
    except Exception as exc:
        elapsed_ms = int((time.perf_counter() - t_start) * 1000)
        return {
            "status": "error",
            "sql": None,
            "answer": None,
            "latency_ms": elapsed_ms,
            "latency_str": f"{elapsed_ms / 1000.0:.2f}s ({elapsed_ms}ms)",
            "error": str(exc),
        }


def update_verification_record(
    question: str,
    sql: Optional[str],
    status: str,
    latency_str: str,
    target_path: Path = PRIMARY_TARGET_PATH,
    sheet_hint: Optional[str] = None,
    answer: Optional[str] = None,
) -> bool:
    """
    Finds the question in verification document and updates:
    - system generated query
    - system generated answer
    - status
    - latency
    - Time Asked (timestamp)
    - Remarks
    Saves immediately.
    """
    if not target_path.exists():
        # Initialize first
        logger.info(f"Target document does not exist. Initializing from source...")
        wb = load_or_create_workbook(DEFAULT_SOURCE_PATH, target_path)
        save_workbook_safely(wb, target_path)

    wb = openpyxl.load_workbook(target_path)
    norm_q = normalize_text(question)

    matched = False
    now_str = time.strftime("%Y-%m-%d %H:%M:%S")
    sheets_to_search = [sheet_hint] if sheet_hint and sheet_hint in wb.sheetnames else wb.sheetnames

    for sname in sheets_to_search:
        ws = wb[sname]
        headers = [ws.cell(1, c).value for c in range(1, ws.max_column + 1)]

        def get_col(col_name: str) -> Optional[int]:
            for idx, h in enumerate(headers, 1):
                if h and col_name.lower() in str(h).strip().lower():
                    return idx
            return None

        q_col = get_col("Questions")
        sql_col = get_col("system generated query")
        ans_col = get_col("system generated answer")
        status_col = get_col("status")
        latency_col = get_col("latency")
        time_col = get_col("time asked") or get_col("timestamp")
        rem_col = get_col("remarks")

        if not q_col or not sql_col:
            continue

        for r in range(2, ws.max_row + 1):
            cell_q = ws.cell(r, q_col).value
            if not cell_q:
                continue

            cell_norm = normalize_text(cell_q)
            # Exact or substring match
            if cell_norm == norm_q or (len(norm_q) > 15 and (norm_q in cell_norm or cell_norm in norm_q)):
                logger.info(f"Matched row {r} in sheet '{sname}' for question: '{cell_q[:40]}...'")

                # Update system generated query
                c_sql = ws.cell(r, sql_col)
                c_sql.value = sql or "N/A"
                c_sql.font = SQL_FONT
                c_sql.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)

                # Update answer
                if ans_col and answer:
                    c_ans = ws.cell(r, ans_col)
                    c_ans.value = answer
                    c_ans.font = CELL_FONT
                    c_ans.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)

                # Update status
                if status_col:
                    c_status = ws.cell(r, status_col)
                    c_status.value = status
                    c_status.alignment = Alignment(horizontal="center", vertical="center")
                    if str(status).lower() == "success":
                        c_status.fill = STATUS_SUCCESS_FILL
                    elif str(status).lower() in ["execution_failed", "error", "validation_failed"]:
                        c_status.fill = STATUS_ERROR_FILL
                    elif str(status).lower() == "clarification_needed":
                        c_status.fill = STATUS_CLARIF_FILL

                # Update latency
                if latency_col:
                    c_lat = ws.cell(r, latency_col)
                    c_lat.value = latency_str
                    c_lat.alignment = Alignment(horizontal="center", vertical="center")

                # Update Time Asked
                if time_col:
                    c_time = ws.cell(r, time_col)
                    c_time.value = now_str
                    c_time.alignment = Alignment(horizontal="center", vertical="center")

                # Update Remarks
                if rem_col:
                    c_rem = ws.cell(r, rem_col)
                    c_rem.value = f"Live Interaction [{now_str}]"
                    c_rem.alignment = Alignment(horizontal="left", vertical="top")

                matched = True
                break

        if matched:
            break

    if not matched:
        # Append as ad-hoc row to Q1 or first sheet
        target_sheet = sheet_hint if sheet_hint and sheet_hint in wb.sheetnames else wb.sheetnames[0]
        ws = wb[target_sheet]
        new_row = ws.max_row + 1
        logger.info(f"Question not found in pre-listed rows. Appending as new row {new_row} in '{target_sheet}'.")

        headers = [ws.cell(1, c).value for c in range(1, ws.max_column + 1)]
        for col_idx, h in enumerate(headers, 1):
            cell = ws.cell(new_row, col_idx)
            cell.font = CELL_FONT
            cell.border = THIN_BORDER
            h_lower = str(h).lower() if h else ""

            if h_lower == "#":
                cell.value = new_row - 1
                cell.alignment = Alignment(horizontal="center", vertical="center")
            elif "question" in h_lower:
                cell.value = question
                cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
            elif "generated answer" in h_lower:
                cell.value = answer or "N/A"
                cell.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
            elif "system generated" in h_lower:
                cell.value = sql or "N/A"
                cell.font = SQL_FONT
                cell.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
            elif "status" in h_lower:
                cell.value = status
                cell.alignment = Alignment(horizontal="center", vertical="center")
                if str(status).lower() == "success":
                    cell.fill = STATUS_SUCCESS_FILL
                elif str(status).lower() in ["execution_failed", "error", "validation_failed"]:
                    cell.fill = STATUS_ERROR_FILL
                elif str(status).lower() == "clarification_needed":
                    cell.fill = STATUS_CLARIF_FILL
            elif "latency" in h_lower:
                cell.value = latency_str
                cell.alignment = Alignment(horizontal="center", vertical="center")
            elif "time asked" in h_lower or "timestamp" in h_lower:
                cell.value = now_str
                cell.alignment = Alignment(horizontal="center", vertical="center")
            elif "remarks" in h_lower:
                cell.value = f"Live User Interaction ({now_str})"
                cell.alignment = Alignment(horizontal="left", vertical="top")

    return save_workbook_safely(wb, target_path)


def process_question_interactive(
    question: str,
    target_path: Path = PRIMARY_TARGET_PATH,
    api_url: str = DEFAULT_API_URL,
    sheet_hint: Optional[str] = None,
):
    """Processes a single question, calls the AI assistant, prints result, and updates Excel."""
    print(f"\n" + "=" * 80)
    print(f"QUESTION: {question}")
    print("=" * 80)
    print("Sending question to Sakthi Sugars AI Assistant...")

    res = ask_ai_assistant(question, api_url=api_url)

    status = res.get("status")
    sql = res.get("sql")
    latency_str = res.get("latency_str")
    error = res.get("error")

    print(f"\nSTATUS  : {status.upper() if status else 'UNKNOWN'}")
    print(f"LATENCY : {latency_str}")

    if sql:
        print("\nSYSTEM GENERATED QUERY:")
        print("-" * 60)
        print(sql)
        print("-" * 60)
    else:
        print(f"\nSYSTEM GENERATED QUERY: None")

    if error:
        print(f"\nERROR   : {error}")

    update_verification_record(
        question=question,
        sql=sql,
        status=status,
        latency_str=latency_str,
        target_path=target_path,
        sheet_hint=sheet_hint,
        answer=res.get("answer"),
    )
    print(f"\n[OK] Updated in: {target_path}")


def run_batch_verification(
    target_path: Path = PRIMARY_TARGET_PATH,
    api_url: str = DEFAULT_API_URL,
    sheet_name: Optional[str] = None,
    delay_between_requests_sec: float = 2.0,
    skip_already_verified: bool = True,
):
    """Batch executes questions from the Excel sheet against the AI assistant."""
    if not target_path.exists():
        logger.info(f"Target document not found. Initializing first...")
        wb = load_or_create_workbook(DEFAULT_SOURCE_PATH, target_path)
        save_workbook_safely(wb, target_path)

    wb = openpyxl.load_workbook(target_path)
    sheets_to_run = [sheet_name] if sheet_name and sheet_name in wb.sheetnames else wb.sheetnames

    total_run = 0
    total_success = 0

    for sname in sheets_to_run:
        ws = wb[sname]
        headers = [ws.cell(1, c).value for c in range(1, ws.max_column + 1)]

        def get_col(name: str):
            for idx, h in enumerate(headers, 1):
                if h and str(h).strip().lower() == name.lower():
                    return idx
            return None

        q_col = get_col("Questions")
        sql_col = get_col("system generated query")
        ans_col = get_col("system generated answer")
        status_col = get_col("status")
        lat_col = get_col("latency")
        time_col = get_col("time asked") or get_col("timestamp")
        rem_col = get_col("remarks")

        if not q_col:
            continue

        print(f"\n=== Processing Sheet: {sname} ===")

        for r in range(2, ws.max_row + 1):
            q_val = ws.cell(r, q_col).value
            if not q_val or str(q_val).strip() == "" or str(q_val).lower().startswith("note"):
                continue

            existing_sql = ws.cell(r, sql_col).value if sql_col else None
            existing_status = ws.cell(r, status_col).value if status_col else None

            if skip_already_verified and existing_sql and existing_status == "success":
                print(f"[{sname} Row {r}] Skipping already verified: {str(q_val)[:40]}...")
                continue

            num_val = ws.cell(r, 1).value
            print(f"\n[{sname} #{num_val} Row {r}] {q_val}")
            res = ask_ai_assistant(q_val, api_url=api_url)

            status = res.get("status", "unknown")
            sql = res.get("sql")
            latency_str = res.get("latency_str", "N/A")
            answer = res.get("answer")
            now_str = time.strftime("%Y-%m-%d %H:%M:%S")

            print(f"  -> Status: {status} | Latency: {latency_str}")
            if sql:
                print(f"  -> Generated SQL: {sql.splitlines()[0]} ... ({len(sql.splitlines())} lines)")

            if sql_col:
                c_sql = ws.cell(r, sql_col)
                c_sql.value = sql or "N/A"
                c_sql.font = SQL_FONT
                c_sql.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)

            if ans_col and answer:
                c_ans = ws.cell(r, ans_col)
                c_ans.value = answer
                c_ans.font = CELL_FONT
                c_ans.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)

            if status_col:
                c_st = ws.cell(r, status_col)
                c_st.value = status
                c_st.alignment = Alignment(horizontal="center", vertical="center")
                if status == "success":
                    c_st.fill = STATUS_SUCCESS_FILL
                elif status in ["execution_failed", "error", "validation_failed"]:
                    c_st.fill = STATUS_ERROR_FILL
                elif status == "clarification_needed":
                    c_st.fill = STATUS_CLARIF_FILL

            if lat_col:
                c_lat = ws.cell(r, lat_col)
                c_lat.value = latency_str
                c_lat.alignment = Alignment(horizontal="center", vertical="center")

            if time_col:
                c_time = ws.cell(r, time_col)
                c_time.value = now_str
                c_time.alignment = Alignment(horizontal="center", vertical="center")

            if rem_col:
                c_rem = ws.cell(r, rem_col)
                c_rem.value = f"Batch Verified [{now_str}]"
                c_rem.alignment = Alignment(horizontal="left", vertical="top")

            total_run += 1
            if status == "success":
                total_success += 1

            # Save periodically after every question to preserve progress
            save_workbook_safely(wb, target_path)

            time.sleep(delay_between_requests_sec)

    print(f"\nBatch processing completed. Total run: {total_run}, Successful: {total_success}")


def print_document_statistics(target_path: Path = PRIMARY_TARGET_PATH):
    """Prints verification statistics of the current document."""
    if not target_path.exists():
        print(f"Document does not exist at: {target_path}")
        return

    wb = openpyxl.load_workbook(target_path, data_only=True)
    print("\n" + "=" * 60)
    print(f"VERIFICATION DOCUMENT SUMMARY: {target_path.name}")
    print("=" * 60)

    total_q = 0
    total_with_sql = 0
    total_success = 0
    status_counts: Dict[str, int] = {}

    for sname in wb.sheetnames:
        ws = wb[sname]
        headers = [ws.cell(1, c).value for c in range(1, ws.max_column + 1)]

        def get_col(name: str):
            for idx, h in enumerate(headers, 1):
                if h and str(h).strip().lower() == name.lower():
                    return idx
            return None

        q_col = get_col("Questions")
        sql_col = get_col("system generated query")
        status_col = get_col("status")

        sheet_q = 0
        sheet_sql = 0

        for r in range(2, ws.max_row + 1):
            q_val = ws.cell(r, q_col).value if q_col else None
            if not q_val or str(q_val).strip() == "" or str(q_val).lower().startswith("note"):
                continue

            sheet_q += 1
            sql_val = ws.cell(r, sql_col).value if sql_col else None
            st_val = ws.cell(r, status_col).value if status_col else None

            if sql_val and str(sql_val).strip() not in ["", "None", "N/A"]:
                sheet_sql += 1

            if st_val:
                s_key = str(st_val).strip()
                status_counts[s_key] = status_counts.get(s_key, 0) + 1
                if s_key.lower() == "success":
                    total_success += 1

        total_q += sheet_q
        total_with_sql += sheet_sql
        print(f"Sheet {sname:<6}: {sheet_q} questions | {sheet_sql} queries generated ({sheet_sql/sheet_q*100:.1f}%)" if sheet_q else f"Sheet {sname}: 0 questions")

    print("-" * 60)
    print(f"Total Questions    : {total_q}")
    print(f"Generated Queries  : {total_with_sql} ({(total_with_sql/total_q*100 if total_q else 0):.1f}%)")
    print(f"Status Breakdown   : {dict(status_counts)}")
    print("=" * 60 + "\n")


def interactive_cli(target_path: Path = PRIMARY_TARGET_PATH, api_url: str = DEFAULT_API_URL):
    """Interactive CLI menu for prompting questions and tracking results."""
    while True:
        print("\n" + "=" * 60)
        print(" SAKTHI SUGARS AI ASSISTANT - VERIFICATION MANAGER")
        print("=" * 60)
        print("1. Ask a question now (records query & latency into document)")
        print("2. Run a specific question by Sheet & Row number")
        print("3. Batch run all questions in Sheet Q1")
        print("4. Batch run all questions in Sheet Q2")
        print("5. Batch run ALL questions in document")
        print("6. View document statistics & progress")
        print("7. Initialize / Reformat verification document")
        print("8. Open verification document in Microsoft Excel")
        print("9. Open interactive HTML preview in web browser")
        print("0. Exit")
        print("-" * 60)

        choice = input("Select an option [0-9]: ").strip()

        if choice == "1":
            q = input("\nEnter your question: ").strip()
            if q:
                process_question_interactive(q, target_path=target_path, api_url=api_url)
        elif choice == "2":
            sheet = input("Enter sheet name (Q1 / Q2) [default Q1]: ").strip() or "Q1"
            row_str = input("Enter question number or row number: ").strip()
            if row_str.isdigit():
                row_num = int(row_str)
                wb = openpyxl.load_workbook(target_path)
                if sheet in wb.sheetnames:
                    ws = wb[sheet]
                    # Find by question # or row index
                    target_q = None
                    for r in range(2, ws.max_row + 1):
                        if ws.cell(r, 1).value == row_num or r == row_num:
                            target_q = ws.cell(r, 2).value
                            break
                    if target_q:
                        process_question_interactive(target_q, target_path=target_path, api_url=api_url, sheet_hint=sheet)
                    else:
                        print(f"Could not find question #{row_num} in sheet '{sheet}'")
                else:
                    print(f"Sheet '{sheet}' not found.")
        elif choice == "3":
            confirm = input("Run all unverified questions in Q1? (y/n): ").strip().lower()
            if confirm == "y":
                run_batch_verification(target_path=target_path, api_url=api_url, sheet_name="Q1")
        elif choice == "4":
            confirm = input("Run all unverified questions in Q2? (y/n): ").strip().lower()
            if confirm == "y":
                run_batch_verification(target_path=target_path, api_url=api_url, sheet_name="Q2")
        elif choice == "5":
            confirm = input("Run ALL unverified questions in document? (y/n): ").strip().lower()
            if confirm == "y":
                run_batch_verification(target_path=target_path, api_url=api_url)
        elif choice == "6":
            print_document_statistics(target_path)
        elif choice == "7":
            confirm = input(f"Initialize / refresh verification document at {target_path}? (y/n): ").strip().lower()
            if confirm == "y":
                wb = load_or_create_workbook(DEFAULT_SOURCE_PATH, target_path)
                save_workbook_safely(wb, target_path)
                print("[OK] Document initialized successfully.")
        elif choice == "8":
            open_document_in_excel(target_path)
        elif choice == "9":
            html_p = WORKSPACE_TARGET_PATH.parent / "verification_document_preview.html"
            if html_p.exists():
                os.startfile(str(html_p))
            else:
                from export_views import export_views
                export_views(str(target_path))
                os.startfile(str(html_p))
        elif choice == "0":
            print("Exiting. Goodbye!")
            break
        else:
            print("Invalid choice, please select 0 to 9.")


def main():
    parser = argparse.ArgumentParser(
        description="Sakthi Sugars AI Assistant Verification Document Tool"
    )
    parser.add_argument(
        "--source",
        type=Path,
        default=DEFAULT_SOURCE_PATH,
        help="Path to source questions Excel file",
    )
    parser.add_argument(
        "--target",
        type=Path,
        default=PRIMARY_TARGET_PATH,
        help="Path to verification document Excel file",
    )
    parser.add_argument(
        "--api-url",
        type=str,
        default=DEFAULT_API_URL,
        help="AI Assistant API chat endpoint",
    )
    parser.add_argument(
        "--open",
        action="store_true",
        help="Open the verification document in Microsoft Excel",
    )
    parser.add_argument(
        "--preview",
        action="store_true",
        help="Export and open HTML/CSV interactive preview",
    )
    parser.add_argument(
        "--init",
        action="store_true",
        help="Initialize/format the verification document from source without querying",
    )
    parser.add_argument(
        "--ask",
        type=str,
        help="Ask a single question and record generated SQL and latency to document",
    )
    parser.add_argument(
        "--run-sheet",
        type=str,
        choices=["Q1", "Q2", "q1", "q2"],
        help="Run batch verification for specified sheet",
    )
    parser.add_argument(
        "--run-all",
        action="store_true",
        help="Run batch verification for all questions in both Q1 and Q2",
    )
    parser.add_argument(
        "--stats",
        action="store_true",
        help="Show statistics of current verification document",
    )
    parser.add_argument(
        "--interactive",
        action="store_true",
        help="Launch interactive terminal menu",
    )

    args = parser.parse_args()

    # If --open flag provided
    if args.open:
        open_document_in_excel(args.target)
        return

    # If --preview flag provided
    if args.preview:
        html_p = WORKSPACE_TARGET_PATH.parent / "verification_document_preview.html"
        from export_views import export_views
        export_views(str(args.target))
        os.startfile(str(html_p))
        return

    # If --init flag provided
    if args.init:
        wb = load_or_create_workbook(args.source, args.target)
        save_workbook_safely(wb, args.target)
        print_document_statistics(args.target)
        return

    # If --ask flag provided
    if args.ask:
        process_question_interactive(
            question=args.ask,
            target_path=args.target,
            api_url=args.api_url,
        )
        return

    # If --run-sheet flag provided
    if args.run_sheet:
        sheet = args.run_sheet.upper()
        run_batch_verification(
            target_path=args.target,
            api_url=args.api_url,
            sheet_name=sheet,
        )
        return

    # If --run-all flag provided
    if args.run_all:
        run_batch_verification(
            target_path=args.target,
            api_url=args.api_url,
        )
        return

    # If --stats flag provided
    if args.stats:
        print_document_statistics(args.target)
        return

    # If no flags or --interactive, start interactive CLI
    interactive_cli(target_path=args.target, api_url=args.api_url)


if __name__ == "__main__":
    main()

