"""
Verification Auto-Recorder Hook for Sakthi Sugars AI Assistant
==============================================================
Whenever a question is asked by the user via the AI assistant (API or UI),
this hook automatically logs and stores it into 'verification document.xlsx' on the Desktop & Workspace:
- Questions (Natural Language)
- system generated query (SQL)
- system generated answer (Clean Executive Summary + Data Summary)
- status (success, error, clarification)
- latency (seconds and ms)
- Remarks / Timestamp
Runs asynchronously in a background thread to never block user requests.
"""

import os
import re
import time
import logging
import threading
from pathlib import Path
from typing import Optional
from difflib import SequenceMatcher

import shutil

logger = logging.getLogger("verification_recorder")

PROJECT_ROOT = Path(__file__).resolve().parents[1]
WORKSPACE_ROOT = Path(
    os.getenv("SAKTHI_WORKSPACE_ROOT", str(PROJECT_ROOT))
).expanduser()
if not WORKSPACE_ROOT.is_absolute():
    WORKSPACE_ROOT = PROJECT_ROOT / WORKSPACE_ROOT

VERIF_FILE_NAME = (
    os.getenv("VERIFICATION_DOCUMENT_NAME")
    or "verification document_qwen_3.5_9b.xlsx"
).strip().strip('"').strip("'")

VERIFICATION_DOCS_DIR = WORKSPACE_ROOT / "verification documents"
DESKTOP_PATH = Path.home() / "Desktop" / VERIF_FILE_NAME
WORKSPACE_PATH = VERIFICATION_DOCS_DIR / VERIF_FILE_NAME
DOCS_PATH = Path.home() / "Documents" / PROJECT_ROOT.name / VERIF_FILE_NAME
FALLBACK_TEMPLATE = VERIFICATION_DOCS_DIR / VERIF_FILE_NAME


def _normalize(t: Optional[str]) -> str:
    if not t:
        return ""
    t = str(t).strip().lower()
    t = re.sub(r"\s+", " ", t)
    t = re.sub(r"[^\w\s]", "", t)
    return t


def _clean_answer(text: Optional[str]) -> str:
    if not text:
        return ""
    t = str(text)
    t = re.sub(r"Based on Sakthi Sugars DB and verified by Sakthi:?\s*", "", t, flags=re.IGNORECASE)
    t = re.sub(r"Based on Sakthi Sugars database records:?\s*", "", t, flags=re.IGNORECASE)
    t = re.sub(r"\[Verified by Sakthi\]\s*", "", t, flags=re.IGNORECASE)
    t = re.sub(r"verified by sakthi sugars db:?\s*", "", t, flags=re.IGNORECASE)
    return t.strip()


def _is_match(cell_norm: str, norm_q: str) -> bool:
    if not cell_norm or not norm_q or len(cell_norm) < 4 or len(norm_q) < 4:
        return False
    if cell_norm == norm_q:
        return True

    # 1. Units MUST match (e.g. unit 1, unit 2, unit 4)
    u1 = re.findall(r"unit\s*[1234]", cell_norm)
    u2 = re.findall(r"unit\s*[1234]", norm_q)
    if u1 != u2:
        return False

    # 2. Holding sizes MUST match (large vs small vs medium)
    for size in ["large", "small", "medium"]:
        if (size in cell_norm) != (size in norm_q):
            return False

    # 3. Negations / Drip polarity MUST match (without / no drip vs with / have drip)
    neg_words = ["without", "no drip", "not have", "have no", "do not"]
    has_neg1 = any(w in cell_norm for w in neg_words)
    has_neg2 = any(w in norm_q for w in neg_words)
    if has_neg1 != has_neg2:
        return False

    # 4. Specific seasons/years MUST match (e.g. 2025 vs 2026 vs 2024)
    y1 = set(re.findall(r"\b20\d\d\b", cell_norm))
    y2 = set(re.findall(r"\b20\d\d\b", norm_q))
    if y1 != y2:
        return False

    # Similarity check
    return SequenceMatcher(None, cell_norm, norm_q).ratio() >= 0.94


def _update_file(
    file_path: Path,
    question: str,
    sql: Optional[str],
    status: str,
    latency_str: str,
    answer: Optional[str] = None,
) -> bool:
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

    if not file_path.exists():
        if FALLBACK_TEMPLATE.exists():
            try:
                shutil.copyfile(FALLBACK_TEMPLATE, file_path)
            except Exception as e:
                logger.warning(f"Could not copy fallback template to {file_path}: {e}")
                return False
        else:
            return False

    HEADER_FONT = Font(name="Segoe UI", size=10, bold=True, color="1E293B")
    HEADER_FILL = PatternFill(start_color="F1F5F9", end_color="F1F5F9", fill_type="solid")
    SQL_FONT = Font(name="Consolas", size=9, color="0F172A")
    CELL_FONT = Font(name="Segoe UI", size=9.5, color="1E293B")
    STATUS_SUCCESS_FILL = PatternFill(start_color="E6F4EA", end_color="E6F4EA", fill_type="solid")
    STATUS_ERROR_FILL = PatternFill(start_color="FCE8E6", end_color="FCE8E6", fill_type="solid")
    STATUS_CLARIF_FILL = PatternFill(start_color="FEF7E0", end_color="FEF7E0", fill_type="solid")
    THIN_BORDER = Border(
        left=Side(style="thin", color="CBD5E1"),
        right=Side(style="thin", color="CBD5E1"),
        top=Side(style="thin", color="CBD5E1"),
        bottom=Side(style="thin", color="CBD5E1"),
    )

    clean_ans = _clean_answer(answer)
    norm_q = _normalize(question)
    wb = openpyxl.load_workbook(file_path)

    matched = False
    now_str = time.strftime("%Y-%m-%d %H:%M:%S")

    # 1. Search existing sheets (Q1, Q2, User Questions) for matching question
    for sname in wb.sheetnames:
        ws = wb[sname]
        headers = [ws.cell(1, c).value for c in range(1, ws.max_column + 1)]

        def get_col(name: str):
            for idx, h in enumerate(headers, 1):
                if h and name.lower() in str(h).strip().lower():
                    return idx
            return None

        q_col = get_col("question")
        sql_col = get_col("system generated query")
        ans_col = get_col("system generated answer")
        status_col = get_col("status")
        lat_col = get_col("latency")
        time_col = get_col("time asked") or get_col("timestamp")
        rem_col = get_col("remarks")

        if not q_col:
            continue

        for r in range(2, ws.max_row + 1):
            cell_q = ws.cell(r, q_col).value
            if not cell_q or not str(cell_q).strip():
                continue

            cell_norm = _normalize(cell_q)
            if _is_match(cell_norm, norm_q):
                # Update SQL
                if sql_col and sql:
                    c_sql = ws.cell(r, sql_col)
                    c_sql.value = sql
                    c_sql.font = SQL_FONT
                    c_sql.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)

                # Update Answer
                if ans_col and clean_ans:
                    c_ans = ws.cell(r, ans_col)
                    c_ans.value = clean_ans
                    c_ans.font = CELL_FONT
                    c_ans.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)

                # Update Status
                if status_col:
                    c_st = ws.cell(r, status_col)
                    c_st.value = status
                    c_st.alignment = Alignment(horizontal="center", vertical="center")
                    if str(status).lower() == "success":
                        c_st.fill = STATUS_SUCCESS_FILL
                    elif str(status).lower() in ["execution_failed", "error", "validation_failed"]:
                        c_st.fill = STATUS_ERROR_FILL
                    elif str(status).lower() == "clarification_needed":
                        c_st.fill = STATUS_CLARIF_FILL

                # Update Latency
                if lat_col:
                    c_lat = ws.cell(r, lat_col)
                    c_lat.value = latency_str
                    c_lat.alignment = Alignment(horizontal="center", vertical="center")

                # Update Time Asked (when the question was asked)
                if time_col:
                    c_time = ws.cell(r, time_col)
                    c_time.value = now_str
                    c_time.font = CELL_FONT
                    c_time.alignment = Alignment(horizontal="center", vertical="center")

                # Update Remarks
                if rem_col:
                    c_rem = ws.cell(r, rem_col)
                    c_rem.value = f"Live Interaction [{now_str}]"
                    c_rem.font = CELL_FONT
                    c_rem.alignment = Alignment(horizontal="left", vertical="top")

                matched = True
                break

        if matched:
            break

    # 2. If NOT matched, append new question row to 'User Questions' sheet and 'Q1' sheet
    if not matched:
        sheets_to_append = []
        if "User Questions" in wb.sheetnames:
            sheets_to_append.append(wb["User Questions"])
        if "Q1" in wb.sheetnames:
            sheets_to_append.append(wb["Q1"])
        if not sheets_to_append:
            sheets_to_append.append(wb[wb.sheetnames[0]])

        for target_ws in sheets_to_append:
            new_r = target_ws.max_row + 1
            headers = [target_ws.cell(1, c).value for c in range(1, target_ws.max_column + 1)]

            for col_idx, h in enumerate(headers, 1):
                cell = target_ws.cell(new_r, col_idx)
                cell.font = CELL_FONT
                cell.border = THIN_BORDER
                h_lower = str(h).lower() if h else ""

                if h_lower == "#":
                    cell.value = new_r - 1
                    cell.alignment = Alignment(horizontal="center", vertical="center")
                elif "question" in h_lower:
                    cell.value = question
                    cell.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
                elif "generated answer" in h_lower:
                    cell.value = clean_ans or "N/A"
                    cell.font = CELL_FONT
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

    try:
        wb.save(file_path)
        logger.info(f"[Auto-Recorder] Recorded in '{file_path.name}' -> {question[:35]}...")
        return True
    except PermissionError:
        # If open in Excel, write to updated copy
        alt_path = file_path.with_name(f"{file_path.stem}_updated{file_path.suffix}")
        try:
            wb.save(alt_path)
            logger.info(f"[Auto-Recorder] Primary locked, saved to '{alt_path.name}'.")
            return True
        except Exception as e:
            logger.error(f"[Auto-Recorder] Failed saving alternate file: {e}")
            return False
    except Exception as e:
        logger.error(f"[Auto-Recorder] Save error: {e}")
        return False


def _record_worker(
    question: str,
    sql: Optional[str],
    status: str,
    latency_ms: int,
    answer: Optional[str] = None,
):
    latency_str = f"{latency_ms / 1000.0:.2f}s ({latency_ms}ms)"
    for path in [DESKTOP_PATH, WORKSPACE_PATH, DOCS_PATH]:
        try:
            _update_file(path, question, sql, status, latency_str, answer)
        except Exception as exc:
            logger.debug(f"[Auto-Recorder] Error updating {path}: {exc}")


def record_verification_interaction(
    question: str,
    sql: Optional[str],
    status: str,
    latency_ms: int,
    answer: Optional[str] = None,
):
    """
    Non-blocking entry point called whenever the user asks ANY question.
    Spawns background daemon thread.
    """
    if not question or not question.strip():
        return

    threading.Thread(
        target=_record_worker,
        args=(question.strip(), sql, status, latency_ms, answer),
        daemon=True,
    ).start()
