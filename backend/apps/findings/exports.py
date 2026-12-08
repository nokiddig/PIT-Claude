"""Synchronous Excel export per engagement (review 02: no worker needed at this scale).

Kept as a pure function of (engagement) → bytes so it can move into a background task later.
"""

import io

from django.utils import timezone
from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Font

from .models import Vulnerability

HEADERS = ["Mã", "Tiêu đề", "Application", "Mức độ", "Trạng thái", "Reporter",
           "Người xử lý", "Hạn xử lý", "Kết luận"]
MAX_ROWS_PER_SHEET = 1_048_575  # Excel row limit minus the header


def _text(ws, value):
    """Every user-supplied value is written as a string cell, never a formula."""
    cell = WriteOnlyCell(ws, value="" if value is None else str(value))
    cell.data_type = "s"
    return cell


def _rows(engagement):
    # All reports of the engagement *and* its application, drafts and closed ones included (AC-16).
    qs = (
        Vulnerability.objects.filter(engagement_id=engagement.pk, application_id=engagement.application_id)
        .select_related("application", "created_by", "assigned_to")
        .order_by("vuln_code")
    )
    for v in qs.iterator(chunk_size=500):
        due = timezone.localtime(v.due_date).strftime("%d/%m/%Y") if v.due_date else ""
        yield [
            v.vuln_code, v.title, v.application.app_code, v.get_severity_display(), v.get_status_display(),
            v.created_by.full_name, v.assigned_to.full_name if v.assigned_to else "", due, v.final_comment,
        ]


def build_engagement_workbook(engagement):
    wb = Workbook(write_only=True)
    sheet_no, ws, count = 1, None, MAX_ROWS_PER_SHEET

    def new_sheet(n):
        sheet = wb.create_sheet(title="Vulnerabilities" if n == 1 else f"Vulnerabilities {n}")
        bold = Font(bold=True)
        header = []
        for h in HEADERS:
            c = _text(sheet, h)
            c.font = bold
            header.append(c)
        sheet.append(header)
        return sheet

    ws = new_sheet(sheet_no)
    count = 0
    for row in _rows(engagement):
        if count >= MAX_ROWS_PER_SHEET:
            sheet_no += 1
            ws, count = new_sheet(sheet_no), 0
        ws.append([_text(ws, v) for v in row])
        count += 1
    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()
