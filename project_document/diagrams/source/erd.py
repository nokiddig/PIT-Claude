"""Entity-relationship diagram of the reference schema project_document/database/db_ver1.0.sql.

Crow's foot notation. Every table, column, key, ON DELETE rule, constraint and index below is copied from
that file; when it changes, change the TABLES / RELATIONS data here and rebuild.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from vtdiagram import FAINT, INK, INK_2, LINE, LINE_STRONG, MUTED, ROLES, SURFACE, SURFACE_2, Canvas, text_width, wrap

ERD_SOURCE = "Nguồn: project_document/database/db_ver1.0.sql. Sinh bằng project_document/diagrams/source/build.py."

ROW_H, HEAD_H, PAD = 24, 38, 12
BADGE_W, BADGE_STEP = 23, 27

# Domain groups reuse the role palette so the colours mean the same thing as on the other diagrams' legends.
GROUPS = {
    "access": (ROLES["admin"], "Tài khoản và phân quyền"),
    "scope": (ROLES["lead"], "Application và engagement"),
    "finding": (ROLES["pentester"], "Báo cáo lỗ hổng"),
    "tag": (ROLES["developer"], "Phân loại bằng tag"),
}
BADGES = {  # text colour on fill; all pass 4.5:1
    "PK": ("#7a4b00", "#fbefd9"),
    "FK": ("#2b3f8f", "#e5e9fb"),
    "UQ": ("#17603f", "#e3f2ea"),
}
ON_DELETE = {"cascade": "#b42318", "set null": "#8a5a00", "no action": MUTED}


@dataclass
class Col:
    name: str
    type: str
    keys: tuple[str, ...] = ()
    null: bool = False
    on_delete: str | None = None


def col(name, type_, *keys, null=False, on_delete=None):
    return Col(name, type_, keys, null, on_delete)


@dataclass
class Table:
    x: float
    y: float
    w: float
    h: float
    rows: dict[str, float] = field(default_factory=dict)

    @property
    def left(self):
        return self.x

    @property
    def right(self):
        return self.x + self.w

    @property
    def top(self):
        return self.y

    @property
    def bottom(self):
        return self.y + self.h

    @property
    def cx(self):
        return self.x + self.w / 2

    def row(self, name):
        return self.rows[name]


TS = "timestamptz"
TABLES = {
    "users": ("access", "Tài khoản", [
        col("id", "uuid", "PK"),
        col("username", "varchar(100)", "UQ"),
        col("email", "varchar(254)", "UQ"),
        col("full_name", "varchar(150)"),
        col("global_role", "global_role_enum"),
        col("is_active", "boolean"),
        col("created_at", TS),
    ], ["Email duy nhất không phân biệt hoa thường: UNIQUE INDEX (LOWER(email))."]),
    "application_members": ("access", "Membership", [
        col("application_id", "uuid", "PK", "FK", on_delete="cascade"),
        col("user_id", "uuid", "PK", "FK", on_delete="cascade"),
        col("app_role", "app_role_enum", "PK"),
        col("assigned_at", TS),
    ], ["Mỗi người một vai trò nghiệp vụ trên mỗi application: UNIQUE (application_id, user_id) "
        "WHERE app_role <> 'owner'."]),
    "applications": ("scope", "Ứng dụng", [
        col("id", "uuid", "PK"),
        col("app_code", "varchar(20)", "UQ"),
        col("name", "varchar(200)"),
        col("description", "text", null=True),
        col("owner_team", "varchar(150)", null=True),
        col("criticality", "app_criticality_enum"),
        col("status", "record_status_enum"),
        col("created_at", TS),
    ], []),
    "engagements": ("scope", "Đợt kiểm thử", [
        col("id", "uuid", "PK"),
        col("application_id", "uuid", "FK", on_delete="cascade"),
        col("name", "varchar(200)"),
        col("scope", "text", null=True),
        col("start_date", "date"),
        col("end_date", "date", null=True),
        col("final_comment", "text", null=True),
        col("status", "record_status_enum"),
        col("created_at", TS),
    ], ["UNIQUE (id, application_id), làm đích cho FK ghép từ vulnerabilities.",
        "CHECK end_date IS NULL OR end_date >= start_date."]),
    "vulnerabilities": ("finding", "Báo cáo lỗ hổng", [
        col("id", "uuid", "PK"),
        col("vuln_code", "varchar(30)", "UQ"),
        col("application_id", "uuid", "FK", on_delete="cascade"),
        col("engagement_id", "uuid", "FK", null=True, on_delete="set null"),
        col("title", "varchar(300)"),
        col("status", "vuln_status_enum"),
        col("severity", "vuln_severity_enum"),
        col("cvss_score", "numeric(3,1)", null=True),
        col("cvss_vector", "varchar(150)", null=True),
        col("affected_assets", "jsonb"),
        col("description", "text"),
        col("technical_details", "text", null=True),
        col("poc", "text", null=True),
        col("impact", "text", null=True),
        col("recommendation", "text", null=True),
        col("final_comment", "text", null=True),
        col("created_by", "uuid", "FK", on_delete="no action"),
        col("assigned_to", "uuid", "FK", null=True, on_delete="set null"),
        col("due_date", TS, null=True),
        col("created_at", TS),
        col("updated_at", TS),
        col("fixed_at", TS, null=True),
    ], ["FK ghép (engagement_id, application_id) tới engagements (id, application_id): engagement phải "
        "thuộc đúng application của báo cáo. Khi xóa engagement chỉ engagement_id về NULL.",
        "CHECK cvss_score từ 0.0 đến 10.0; CHECK jsonb_typeof(affected_assets) = 'array'.",
        "INDEX (application_id, status), (engagement_id), (severity), (assigned_to)."]),
    "attachments": ("finding", "Minh chứng", [
        col("id", "uuid", "PK"),
        col("vulnerability_id", "uuid", "FK", on_delete="cascade"),
        col("uploaded_by", "uuid", "FK", on_delete="no action"),
        col("file_name", "varchar(255)"),
        col("file_url", "text"),
        col("mime_type", "varchar(100)", null=True),
        col("section", "attachment_section_enum"),
        col("created_at", TS),
    ], []),
    "vuln_comments": ("finding", "Bình luận", [
        col("id", "uuid", "PK"),
        col("vulnerability_id", "uuid", "FK", on_delete="cascade"),
        col("user_id", "uuid", "FK", on_delete="no action"),
        col("content", "text"),
        col("is_edit", "boolean"),
        col("created_at", TS),
    ], ["INDEX (vulnerability_id, created_at)."]),
    "vuln_status_logs": ("finding", "Lịch sử trạng thái", [
        col("id", "uuid", "PK"),
        col("vulnerability_id", "uuid", "FK", on_delete="cascade"),
        col("changed_by", "uuid", "FK", on_delete="no action"),
        col("old_status", "vuln_status_enum", null=True),
        col("new_status", "vuln_status_enum"),
        col("note", "text", null=True),
        col("changed_at", TS),
    ], ["INDEX (vulnerability_id, changed_at)."]),
    "vulnerability_tags": ("tag", "Gắn tag", [
        col("vulnerability_id", "uuid", "PK", "FK", on_delete="cascade"),
        col("tag_id", "uuid", "PK", "FK", on_delete="cascade"),
    ], []),
    "tags": ("tag", "Tag", [
        col("id", "uuid", "PK"),
        col("name", "varchar(50)", "UQ"),
        col("color_hex", "varchar(7)", null=True),
    ], []),
}

ENUMS = [
    ("global_role_enum", "admin, lead, pentester, developer", "users.global_role, mặc định developer"),
    ("app_role_enum", "owner, pentester, dev_maintainer, dev_viewer",
     "application_members.app_role, mặc định dev_viewer"),
    ("app_criticality_enum", "tier1, tier2, tier3", "applications.criticality, mặc định tier2"),
    ("record_status_enum", "active, archived", "applications.status và engagements.status, mặc định active"),
    ("vuln_status_enum", "new, in_progress, in_review, fixed, wont_fix, draft",
     "vulnerabilities.status (mặc định draft); vuln_status_logs.old_status, new_status"),
    ("vuln_severity_enum", "critical, high, medium, low, info", "vulnerabilities.severity, mặc định medium"),
    ("attachment_section_enum", "poc, retest_evidence, general", "attachments.section, mặc định poc"),
]


# ---------------------------------------------------------------------------
# Drawing helpers
# ---------------------------------------------------------------------------

def draw_table(c: Canvas, x, y, w, name) -> Table:
    group, caption, columns, notes = TABLES[name]
    role = GROUPS[group][0]
    slots = max(len(k.keys) for k in columns)
    note_lines = [line for note in notes for line in wrap(note, 11.5, 400, w - 2 * PAD)]
    body_h = ROW_H * len(columns)
    foot_h = len(note_lines) * 16 + 14 if note_lines else 0
    h = HEAD_H + body_h + foot_h
    table = Table(x, y, w, h)

    c.rect(x, y, w, h, fill=SURFACE, r=8)
    # Header band: rounded on top only, with a group-colour accent that follows the rounded left corner.
    c.rect(x, y, 16, HEAD_H, fill=role.color, r=8)
    c.rect(x, y + HEAD_H / 2, 16, HEAD_H / 2, fill=role.color, r=0)
    c.rect(x + 4, y, w - 4, HEAD_H, fill=role.soft, r=8)
    c.rect(x + 4, y, 16, HEAD_H, fill=role.soft, r=0)
    c.rect(x + 4, y + HEAD_H / 2, w - 4, HEAD_H / 2, fill=role.soft, r=0)
    c.line((x, y + HEAD_H), (x + w, y + HEAD_H), color=LINE_STRONG, layer="nodes")
    c.text(x + PAD + 2, y + HEAD_H / 2 + 1, name, size=14, weight=600, anchor="start")
    c.text(x + w - PAD, y + HEAD_H / 2 + 1, caption, size=11.5, fill=MUTED, anchor="end")

    name_x = x + PAD + 12 + slots * BADGE_STEP + (2 if slots else 0)
    for i, column in enumerate(columns):
        cy = y + HEAD_H + ROW_H * (i + 0.5)
        table.rows[column.name] = cy
        if i:
            c.line((x + 1, cy - ROW_H / 2), (x + w - 1, cy - ROW_H / 2), color="#eef1f5", layer="nodes")
        if column.null:
            c.circle(x + PAD + 3, cy, 3, fill=SURFACE, stroke=FAINT, width=1.2)
        else:
            c.circle(x + PAD + 3, cy, 3, fill=INK_2)
        bx = x + PAD + 12
        for key in column.keys:
            fg, bg = BADGES[key]
            c.rect(bx, cy - 7.5, BADGE_W, 15, fill=bg, r=3)
            c.text(bx + BADGE_W / 2, cy + 0.5, key, size=9.5, weight=600, fill=fg)
            bx += BADGE_STEP
        c.text(name_x, cy, column.name, size=13, weight=600 if "PK" in column.keys else 400, anchor="start")
        type_right = x + w - PAD
        if column.on_delete:
            c.text(type_right, cy, column.on_delete, size=11.5, fill=ON_DELETE[column.on_delete], anchor="end")
            type_right -= text_width(column.on_delete, 11.5) + 8
        c.text(type_right, cy, column.type, size=12, fill=MUTED, anchor="end")
        free = type_right - text_width(column.type, 12) - (name_x + text_width(column.name, 13, 600))
        if free < 10:
            raise ValueError(f"{name}.{column.name}: widen the table ({free:.0f}px left)")

    if note_lines:
        fy = y + HEAD_H + body_h
        c.line((x, fy), (x + w, fy), color=LINE, layer="nodes")
        c.lines(x + PAD, fy + foot_h / 2, note_lines, size=11.5, fill=MUTED, anchor="start", lh=16)
    c.rect(x, y, w, h, fill="none", stroke=LINE_STRONG, width=1.2, r=8)
    return table


def _end_mark(c: Canvas, p, q, kind):
    """Crow's foot glyph at endpoint p of a relation whose next point is q."""
    length = math.dist(p, q)
    dx, dy = (q[0] - p[0]) / length, (q[1] - p[1]) / length
    nx, ny = -dy, dx

    def at(a, b=0.0):
        return f"{p[0] + dx * a + nx * b:.1f},{p[1] + dy * a + ny * b:.1f}"

    strokes, ring = [], None
    if kind == "one":  # exactly one: ||
        strokes = [f"M{at(9, -7)}L{at(9, 7)}", f"M{at(15, -7)}L{at(15, 7)}"]
    elif kind == "zero_one":  # zero or one: o|
        strokes, ring = [f"M{at(9, -7)}L{at(9, 7)}"], 21
    elif kind == "many":  # zero or many: o<
        strokes, ring = [f"M{at(0, -8)}L{at(14)}L{at(0, 8)}", f"M{at(0)}L{at(14)}"], 21
    c.layers["edges"].append(
        f'<path d="{"".join(strokes)}" fill="none" stroke="{INK_2}" stroke-width="1.4" stroke-linecap="round"/>'
    )
    if ring:
        cx, cy = (float(v) for v in at(ring).split(","))
        c.layers["edges"].append(
            f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="5" fill="{SURFACE}" stroke="{INK_2}" stroke-width="1.4"/>'
        )


def relate(c: Canvas, points, *, optional=False):
    """Parent end first. A nullable FK makes the parent end 'zero or one'."""
    c.path(points, head=None, color=INK_2, width=1.3)
    _end_mark(c, points[0], points[1], "zero_one" if optional else "one")
    _end_mark(c, points[-1], points[-2], "many")


def legend(c: Canvas, x, y, w):
    """Notation key; every entry wraps to the column width."""
    c.text(x, y, "Ký hiệu", size=14, weight=600, anchor="start")
    y += 22

    def entry(text, indent, draw):
        nonlocal y
        lines = wrap(text, 12.5, 400, w - indent)
        h = max(len(lines) * 18, 22)
        cy = y + h / 2
        draw(cy)
        c.lines(x + indent, cy, lines, size=12.5, anchor="start", lh=18)
        y += h + 10

    entry("Một bản ghi cha, không hoặc nhiều bản ghi con", 86,
          lambda cy: relate(c, [(x, cy), (x + 70, cy)]))
    entry("Bản ghi cha có thể không có, vì FK cho phép NULL", 86,
          lambda cy: relate(c, [(x, cy), (x + 70, cy)], optional=True))
    entry("Cột bắt buộc, NOT NULL", 22, lambda cy: c.circle(x + 6, cy, 3, fill=INK_2))
    entry("Cột cho phép NULL", 22, lambda cy: c.circle(x + 6, cy, 3, fill=SURFACE, stroke=FAINT, width=1.2))

    def badge(key):
        def draw(cy):
            fg, bg = BADGES[key]
            c.rect(x, cy - 7.5, BADGE_W, 15, fill=bg, r=3)
            c.text(x + BADGE_W / 2, cy + 0.5, key, size=9.5, weight=600, fill=fg)
        return draw

    for key, meaning in (("PK", "Khóa chính"), ("FK", "Khóa ngoại"), ("UQ", "Giá trị duy nhất")):
        entry(meaning, 34, badge(key))
    entry("Chữ cạnh mỗi FK là hành vi ON DELETE khi bản ghi cha bị xóa: cascade xóa theo, set null đặt về "
          "NULL, no action chặn việc xóa.", 0, lambda cy: None)
    y += 4

    def swatch(role):
        def draw(cy):
            c.rect(x, cy - 9, 18, 18, fill=role.soft, r=3)
            c.rect(x, cy - 9, 4, 18, fill=role.color, r=0)
        return draw

    for role, label in GROUPS.values():
        entry(label, 30, swatch(role))
    return y


def enum_table(c: Canvas, x, y, w):
    widths = (220, 380, w - 600)
    head = ("Kiểu ENUM", "Giá trị", "Dùng ở cột")
    row_h, head_h = 30, 34
    h = head_h + row_h * len(ENUMS)
    c.rect(x, y, w, h, fill=SURFACE, r=8)
    c.rect(x, y, w, head_h, fill=SURFACE_2, r=8)
    c.rect(x, y + head_h / 2, w, head_h / 2, fill=SURFACE_2, r=0)
    c.line((x, y + head_h), (x + w, y + head_h), color=LINE_STRONG, layer="nodes")
    cx = x
    for width, text in zip(widths, head, strict=True):
        c.text(cx + PAD + 4, y + head_h / 2, text, size=12.5, weight=600, fill=INK_2, anchor="start")
        cx += width
    for i, row in enumerate(ENUMS):
        cy = y + head_h + row_h * (i + 0.5)
        if i:
            c.line((x + 1, cy - row_h / 2), (x + w - 1, cy - row_h / 2), color="#eef1f5", layer="nodes")
        cx = x
        for j, (width, text) in enumerate(zip(widths, row, strict=True)):
            if text_width(text, 12.5, 600 if j == 0 else 400) > width - 2 * PAD - 4:
                raise ValueError(f"enum table: '{text}' does not fit")
            c.text(cx + PAD + 4, cy, text, size=12.5, weight=600 if j == 0 else 400,
                   fill=INK if j < 2 else INK_2, anchor="start")
            cx += width
    c.rect(x, y, w, h, fill="none", stroke=LINE_STRONG, width=1.2, r=8)
    return y + h


# ---------------------------------------------------------------------------
# The diagram
# ---------------------------------------------------------------------------

def erd() -> Canvas:
    W = 1726
    c = Canvas(W, 0, "Sơ đồ quan hệ dữ liệu Vulntrack")
    c.header(
        "Sơ đồ quan hệ dữ liệu (ERD)",
        "Schema tham chiếu database/db_ver1.0.sql: 10 bảng và 7 kiểu ENUM trên PostgreSQL. Đường nối đi từ bảng "
        "cha (khóa chính) tới bảng con (khóa ngoại). Schema đang chạy trong backend đã mở rộng bản này, xem "
        "review/03 mục 6.",
        max_width=1300,
    )
    ax, bx, cx, dx = 48, 458, 898, 1378
    aw, bw, cw, dw = 290, 320, 360, 300
    top = 170

    members = draw_table(c, bx, top, bw, "application_members")
    apps = draw_table(c, cx, top, cw, "applications")
    users = draw_table(c, ax, top + 40, aw, "users")
    engagements = draw_table(c, dx, top, dw, "engagements")
    row2 = max(members.bottom, apps.bottom) + 96
    attachments = draw_table(c, bx, row2, bw, "attachments")
    vulns = draw_table(c, cx, row2, cw, "vulnerabilities")
    comments = draw_table(c, bx, attachments.bottom + 52, bw, "vuln_comments")
    logs = draw_table(c, bx, comments.bottom + 52, bw, "vuln_status_logs")
    vtags = draw_table(c, dx, vulns.row("engagement_id") + 70, dw, "vulnerability_tags")
    tags = draw_table(c, dx, vtags.bottom + 70, dw, "tags")

    # Membership joins users and applications.
    y = members.row("user_id")
    relate(c, [(users.right, y), (members.left, y)])
    y = members.row("application_id")
    relate(c, [(apps.left, y), (members.right, y)])
    # Application owns engagements and reports.
    y = engagements.row("application_id")
    relate(c, [(apps.right, y), (engagements.left, y)])
    relate(c, [(apps.cx, apps.bottom), (apps.cx, vulns.top)])
    # Composite FK: the report's engagement must belong to the same application.
    y = vulns.row("engagement_id")
    relate(c, [(engagements.cx, engagements.bottom), (engagements.cx, y), (vulns.right, y)], optional=True)
    c.label((vulns.right + engagements.cx) / 2, y - 8, "(engagement_id, application_id)", size=11.5,
            valign="bottom")
    # Report children.
    for child in (attachments, comments, logs):
        y = child.row("vulnerability_id")
        relate(c, [(vulns.left, y), (child.right, y)])
    y = vtags.row("vulnerability_id")
    relate(c, [(vulns.right, y), (vtags.left, y)])
    relate(c, [(tags.cx, tags.top), (tags.cx, vtags.bottom)])

    # users -> vulnerabilities, twice. They cross column B in the gap above attachments and drop into the
    # top of the report table, above the attachments link; the outer one turns further right so the two
    # never cross.
    gap_mid = (members.bottom + attachments.top) / 2
    for (fk, optional), sy, turn, ey in (
        (("created_by", False), gap_mid - 16, bx + bw + 74, vulns.top + 22),
        (("assigned_to", True), gap_mid + 16, bx + bw + 46, vulns.top + 48),
    ):
        relate(c, [(users.right, sy), (turn, sy), (turn, ey), (vulns.left, ey)], optional=optional)
        c.label(bx + bw / 2, sy - 8, fk, size=11.5, valign="bottom")
    # users -> attachments, comments, logs: separate lanes under users, the nearest lane serves the
    # highest table so no two lanes cross.
    for child, fk, lane in ((attachments, "uploaded_by", users.right - 34), (comments, "user_id", users.right - 64),
                            (logs, "changed_by", users.right - 94)):
        y = child.row(fk)
        relate(c, [(lane, users.bottom), (lane, y), (child.left, y)])

    ly = legend(c, dx, tags.bottom + 56, dw)
    bottom = enum_table(c, ax, max(logs.bottom, vulns.bottom, ly) + 56, W - 2 * ax)
    c.height = int(bottom + 70)
    c.footer(ERD_SOURCE)
    return c
