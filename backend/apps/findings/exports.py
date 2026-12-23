"""Synchronous Excel export per engagement, or of the filtered Vulnerabilities list (review 02: no worker
needed at this scale). Both use the same file layout.

Kept as pure functions of their input → bytes so they can move into a background task later.
Layout (DEC-23): one row per published report, worst severity first, Times New Roman 12, bordered table,
Markdown fields written as the plain text the preview shows. The MINH CHỨNG column ends with a link to
every file of the report's evidence section; opening one still needs a Vulntrack session with read access.
"""

import io
import unicodedata

from django.conf import settings
from django.db.models import Prefetch
from django.urls import reverse
from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from apps.attachments.models import Attachment
from apps.core.markdown import to_plain_text

from .filters import severity_rank
from .models import Vulnerability, VulnStatus

# (header, column width in characters)
COLUMNS = [
    ("STT", 6),
    ("ID", 13),
    ("TÊN LỖ HỔNG", 32),
    ("MÔ TẢ", 60),
    ("MỨC ĐỘ ẢNH HƯỞNG", 45),
    ("TÀI NGUYÊN BỊ ẢNH HƯỞNG", 32),
    ("MINH CHỨNG", 60),
    ("MỨC ĐỘ NGHIÊM TRỌNG", 18),
    ("YÊU CẦU XỬ LÝ", 50),
]
SHORT_COLUMNS = {0, 1, 7}  # STT, ID, MỨC ĐỘ NGHIÊM TRỌNG: centred
SEVERITY_COLUMN = 7

HEADER_FILL = "FADADD"  # light pink
# (fill, text) per severity. The four main levels reuse the app's light-theme colours (tokens.css) so the
# file matches what users see on screen; Info is a pale neutral so it does not compete with them.
SEVERITY_STYLES = {
    "critical": ("C2410C", "FFFFFF"),
    "high": ("D2A92A", "1D1600"),
    "medium": ("2F6DB5", "FFFFFF"),
    "low": ("454E5B", "FFFFFF"),
    "info": ("E7E6E6", "000000"),
}
CELL_LIMIT = 32_767  # Excel rejects longer cell text
TRUNCATED = "… [đã cắt bớt, xem đầy đủ trên Vulntrack]"
MAX_ROWS_PER_SHEET = 1_048_575  # Excel row limit minus the header
LINE_HEIGHT = 15.75  # points per line of Times New Roman 12 (Excel's own row height for that font)
MAX_ROW_HEIGHT = 409  # Excel's limit, in points

FONT = "Times New Roman"
SIZE = 12
_thin = Side(style="thin", color="000000")
BORDER = Border(left=_thin, right=_thin, top=_thin, bottom=_thin)
BODY_FONT = Font(name=FONT, size=SIZE)
HEADER_FONT = Font(name=FONT, size=SIZE, bold=True)
# Colours are written as opaque ARGB: openpyxl would store "00" alpha, which some viewers render as transparent.
HEADER_PINK = PatternFill("solid", fgColor="FF" + HEADER_FILL)
CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)
TEXT = Alignment(horizontal="left", vertical="top", wrap_text=True)
SEVERITY_CELL = {
    key: (Font(name=FONT, size=SIZE, bold=True, color="FF" + ink), PatternFill("solid", fgColor="FF" + fill))
    for key, (fill, ink) in SEVERITY_STYLES.items()
}


def _clean(value):
    # Control characters (pasted terminal output in a PoC) are invalid in XLSX and would abort the export.
    text = ILLEGAL_CHARACTERS_RE.sub("", value)
    if len(text) > CELL_LIMIT:
        text = text[: CELL_LIMIT - len(TRUNCATED)] + TRUNCATED
    return text


# Row heights are written into the file because Excel only auto-fits a row when someone edits it, and
# other viewers never do. They are estimated from Times New Roman widths (in em) and lean high, so a
# little blank space is preferred over cut-off text.
_NARROW = frozenset(" .,:;'|!ijlt/[]()-frI`")
_WIDE = frozenset("mwMW@%&")


def _char_em(ch):
    if ch in _NARROW:
        return 0.33
    if ch in _WIDE:
        return 0.95
    return 0.73 if ch.isupper() else 0.5  # lowercase and digits average ~0.46 em


def _text_em(text):
    # Vietnamese tone marks sit above or below the letter and add no width.
    return sum(_char_em(c) for c in unicodedata.normalize("NFD", text) if not unicodedata.combining(c))


def line_count(text, width, *, bold=False):
    """Lines a cell needs once Excel wraps `text` in a column `width` characters wide."""
    # Column width counts Calibri 11 digits (7 px); Times New Roman 12 is 16 px per em; minus cell padding.
    capacity = (width * 7 - 8) / 16 / (1.08 if bold else 1)
    space = _char_em(" ")
    lines = 0
    for paragraph in text.split("\n"):
        lines += 1
        used = 0.0
        for word in paragraph.split(" "):
            needed = _text_em(word)
            if used and used + space + needed <= capacity:
                used += space + needed
                continue
            if used:
                lines += 1
            while needed > capacity:  # a word longer than the column breaks anywhere
                lines += 1
                needed -= capacity
            used = needed
    return lines


def _row_height(values, *, bold=False):
    lines = max(line_count(str(v), width, bold=bold) for v, (_, width) in zip(values, COLUMNS, strict=True))
    return min(lines * LINE_HEIGHT, MAX_ROW_HEIGHT)


def _cell(ws, value, *, font=BODY_FONT, fill=None, align=TEXT):
    if isinstance(value, str):
        cell = WriteOnlyCell(ws, value=_clean(value))
        cell.data_type = "s"  # user text is never a formula, even when it starts with = + - @
    else:
        cell = WriteOnlyCell(ws, value=value)
    cell.font, cell.border, cell.alignment = font, BORDER, align
    if fill is not None:
        cell.fill = fill
    return cell


def _description(vuln):
    details = to_plain_text(vuln.technical_details)
    parts = [to_plain_text(vuln.description), f"Chi tiết kỹ thuật:\n{details}" if details else ""]
    return "\n\n".join(p for p in parts if p)


def _evidence_links(vuln):
    lines = [
        f"• {a.file_name} ({a.get_section_display()}): {settings.SITE_URL}{reverse('attachments:content', args=[a.pk])}"
        for a in vuln.evidence_files
    ]
    return "Tệp minh chứng:\n" + "\n".join(lines) if lines else ""


def _evidence(vuln):
    poc, links = to_plain_text(vuln.poc), _evidence_links(vuln)
    if not links:
        return poc
    room = CELL_LIMIT - len(links) - 2
    if len(poc) > room:  # cut the PoC text, not the links: they are the only way to the files
        poc = poc[: max(room - len(TRUNCATED), 0)] + TRUNCATED
    return f"{poc}\n\n{links}" if poc else links


def _values(number, vuln):
    return [
        number,
        vuln.vuln_code,
        vuln.title,
        _description(vuln),
        to_plain_text(vuln.impact),
        "\n".join(str(a) for a in vuln.affected_assets or []),
        _evidence(vuln),
        vuln.get_severity_display(),
        to_plain_text(vuln.recommendation),
    ]


def _row(ws, values, severity):
    cells = []
    for i, value in enumerate(values):
        if i == SEVERITY_COLUMN:
            font, fill = SEVERITY_CELL[severity]
            cells.append(_cell(ws, value, font=font, fill=fill, align=CENTER))
        else:
            cells.append(_cell(ws, value, align=CENTER if i in SHORT_COLUMNS else TEXT))
    return cells


def _published_with_evidence(queryset):
    # Drafts are not reviewed yet and never leave the application (DEC-23, AC-16). The evidence files are
    # those of the "Minh chứng" section of the report page: not removed, not images inside Markdown.
    return queryset.exclude(status=VulnStatus.DRAFT).prefetch_related(Prefetch(
        "attachments",
        queryset=Attachment.objects.filter(deleted_at__isnull=True, is_inline=False).order_by("created_at", "id"),
        to_attr="evidence_files",
    ))


def _reports(engagement):
    # Published reports of the engagement *and* its application, closed ones included, worst first.
    return _published_with_evidence(
        Vulnerability.objects.filter(engagement_id=engagement.pk, application_id=engagement.application_id)
        .order_by(severity_rank(), "vuln_code")
    )


def _new_sheet(wb, n):
    ws = wb.create_sheet(title="Vulnerabilities" if n == 1 else f"Vulnerabilities {n}")
    for i, (_, width) in enumerate(COLUMNS, start=1):
        ws.column_dimensions[get_column_letter(i)].width = width
    ws.freeze_panes = "A2"
    ws.print_title_rows = "1:1"  # repeat the header on every printed page
    ws.page_setup.orientation = "landscape"
    ws.row_dimensions[1].height = _row_height([title for title, _ in COLUMNS], bold=True)
    ws.append([_cell(ws, title, font=HEADER_FONT, fill=HEADER_PINK, align=CENTER) for title, _ in COLUMNS])
    return ws


def _build(reports):
    """Write `reports` in their order; return (xlsx bytes, number of rows)."""
    wb = Workbook(write_only=True)
    sheet_no, number = 1, 0
    ws, count = _new_sheet(wb, sheet_no), 0
    for number, vuln in enumerate(reports.iterator(chunk_size=500), start=1):
        if count >= MAX_ROWS_PER_SHEET:
            sheet_no += 1
            ws, count = _new_sheet(wb, sheet_no), 0
        values = _values(number, vuln)
        ws.row_dimensions[count + 2].height = _row_height(values)  # must be set before the row is streamed
        ws.append(_row(ws, values, vuln.severity))
        count += 1
    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue(), number


def build_engagement_workbook(engagement):
    return _build(_reports(engagement))[0]


def build_list_workbook(queryset):
    """The Vulnerabilities list as filtered and sorted on screen (DEC-34); returns (bytes, rows).

    `queryset` must already be scoped by permissions.exportable_vulnerabilities; its order is kept.
    """
    return _build(_published_with_evidence(queryset))
