"""
Helper to export verification document to HTML and CSV for instant viewing
"""
import html
import csv
import openpyxl
from pathlib import Path

def export_views(xlsx_path_str: str = r"C:\Users\abcom\Desktop\verification document.xlsx"):
    verif_dir = Path(__file__).resolve().parent / "verification documents"
    path = Path(xlsx_path_str)
    if not path.exists():
        path = verif_dir / "verification document.xlsx"
    
    wb = openpyxl.load_workbook(path, data_only=True)
    out_dir = verif_dir

    # CSV Exports
    for sname in wb.sheetnames:
        ws = wb[sname]
        csv_file = out_dir / f"verification_document_{sname}.csv"
        with open(csv_file, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            for r in range(1, ws.max_row + 1):
                vals = [ws.cell(r, c).value for c in range(1, ws.max_column + 1)]
                if any(vals):
                    writer.writerow(["" if v is None else str(v) for v in vals])
        print(f"Generated CSV: {csv_file}")

    # HTML Preview
    html_file = out_dir / "verification_document_preview.html"
    html_lines = [
        "<!DOCTYPE html>",
        "<html lang='en'>",
        "<head>",
        "<meta charset='UTF-8'>",
        "<title>Verification Document - Preview</title>",
        "<style>",
        "  body { font-family: -apple-system, Segoe UI, Roboto, sans-serif; background: #0f172a; color: #f8fafc; margin: 0; padding: 20px; }",
        "  h1 { color: #38bdf8; font-size: 22px; margin-bottom: 4px; }",
        "  .sub { color: #94a3b8; font-size: 13px; margin-bottom: 16px; }",
        "  .tabs { display: flex; gap: 8px; margin-bottom: 12px; }",
        "  .tab-btn { background: #1e293b; color: #94a3b8; border: 1px solid #334155; padding: 8px 16px; border-radius: 6px; cursor: pointer; font-weight: 600; font-size: 13px; }",
        "  .tab-btn.active { background: #0284c7; color: #fff; border-color: #0284c7; }",
        "  .table-box { background: #1e293b; border-radius: 8px; overflow: auto; border: 1px solid #334155; max-height: 82vh; }",
        "  table { width: 100%; border-collapse: collapse; font-size: 12.5px; text-align: left; }",
        "  th { background: #090d16; color: #f1f5f9; padding: 10px 12px; font-weight: 600; border-bottom: 2px solid #334155; position: sticky; top: 0; z-index: 10; white-space: nowrap; }",
        "  td { padding: 9px 12px; border-bottom: 1px solid #334155; vertical-align: top; }",
        "  tr:hover td { background: #243248; }",
        "  .badge { display: inline-block; padding: 2px 7px; border-radius: 9999px; font-size: 11px; font-weight: 600; text-transform: uppercase; }",
        "  .badge-success { background: #065f46; color: #6ee7b7; border: 1px solid #059669; }",
        "  .badge-failed, .badge-error { background: #7f1d1d; color: #fca5a5; border: 1px solid #dc2626; }",
        "  .badge-clarif { background: #78350f; color: #fde68a; border: 1px solid #d97706; }",
        "  .sql-code { font-family: Consolas, monospace; font-size: 11.5px; background: #090d16; padding: 7px 10px; border-radius: 5px; border: 1px solid #334155; white-space: pre-wrap; word-break: break-word; color: #7dd3fc; max-width: 550px; }",
        "  .latency { font-family: Consolas, monospace; color: #fcd34d; font-size: 12px; white-space: nowrap; }",
        "  .q-cell { min-width: 250px; max-width: 320px; font-weight: 500; }",
        "  .num-cell { text-align: center; color: #64748b; font-weight: bold; }",
        "</style>",
        "<script>",
        "function switchTab(name) {",
        "  document.querySelectorAll('.sheet-div').forEach(d => d.style.display = 'none');",
        "  document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));",
        "  document.getElementById('tab-' + name).style.display = 'block';",
        "  document.getElementById('btn-' + name).classList.add('active');",
        "}",
        "</script>",
        "</head>",
        "<body>",
        "<h1>Sakthi Sugars AI Assistant — Verification Document Preview</h1>",
        f"<div class='sub'>Displaying sheets from: <code>{path}</code> | <a href='javascript:location.reload()' style='color:#38bdf8;'>Reload Data</a></div>",
        "<div class='tabs'>"
    ]

    for idx, sname in enumerate(wb.sheetnames):
        act = " active" if idx == 0 else ""
        html_lines.append(f"<button id='btn-{sname}' class='tab-btn{act}' onclick='switchTab(\"{sname}\")'>Sheet {sname}</button>")
    html_lines.append("</div>")

    for idx, sname in enumerate(wb.sheetnames):
        ws = wb[sname]
        disp = "block" if idx == 0 else "none"
        html_lines.append(f"<div id='tab-{sname}' class='sheet-div table-box' style='display:{disp};'>")
        html_lines.append("<table><thead><tr>")

        headers = [ws.cell(1, c).value for c in range(1, ws.max_column + 1)]
        while headers and headers[-1] is None:
            headers.pop()

        for h in headers:
            html_lines.append(f"<th>{html.escape(str(h or ''))}</th>")
        html_lines.append("</tr></thead><tbody>")

        for r in range(2, ws.max_row + 1):
            row_vals = [ws.cell(r, c).value for c in range(1, len(headers) + 1)]
            if not any(row_vals):
                continue
            html_lines.append("<tr>")
            for h, v in zip(headers, row_vals):
                h_low = str(h).lower() if h else ""
                v_str = "" if v is None else str(v)
                esc = html.escape(v_str)

                if h_low == "#":
                    html_lines.append(f"<td class='num-cell'>{esc}</td>")
                elif "question" in h_low:
                    html_lines.append(f"<td class='q-cell'>{esc}</td>")
                elif "system generated" in h_low:
                    if v_str and v_str not in ["None", "N/A"]:
                        html_lines.append(f"<td><div class='sql-code'>{esc}</div></td>")
                    else:
                        html_lines.append(f"<td style='color:#64748b; font-style:italic;'>{esc or '—'}</td>")
                elif h_low == "status":
                    low = v_str.lower()
                    if low == "success":
                        b_cls = "badge-success"
                    elif "fail" in low or "error" in low:
                        b_cls = "badge-failed"
                    elif "clarif" in low:
                        b_cls = "badge-clarif"
                    else:
                        b_cls = ""
                    badge = f"<span class='badge {b_cls}'>{esc}</span>" if esc else "—"
                    html_lines.append(f"<td>{badge}</td>")
                elif h_low == "latency":
                    html_lines.append(f"<td class='latency'>{esc}</td>")
                else:
                    html_lines.append(f"<td>{esc}</td>")
            html_lines.append("</tr>")
        html_lines.append("</tbody></table></div>")

    html_lines.append("</body></html>")

    with open(html_file, "w", encoding="utf-8") as f:
        f.write("\n".join(html_lines))
    print(f"Generated HTML Preview: {html_file}")

if __name__ == "__main__":
    export_views()

