#!/usr/bin/env python3
"""Sinh các sơ đồ tài liệu Vulntrack vào project_document/diagrams/ (SVG, kèm PNG).

    python3 project_document/diagrams/source/build.py             # SVG + PNG (cần selenium và chromium)
    python3 project_document/diagrams/source/build.py --svg-only

Chữ trên sơ đồ bám theo function/access-control.md, review/03-implementation-decisions.md (DEC-xx)
và backend/apps/core/permissions.py. Khi một quy tắc ở đó thay đổi, sửa chuỗi tương ứng ở đây rồi chạy lại.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # keep project_document free of __pycache__
sys.path.insert(0, str(Path(__file__).resolve().parent))

from erd import erd  # noqa: E402
from vtdiagram import (  # noqa: E402
    FAINT,
    INK,
    INK_2,
    LINE,
    LINE_STRONG,
    MUTED,
    ROLES,
    SURFACE,
    SURFACE_2,
    Canvas,
    ellipse_height,
    render_png,
    wrap,
)

OUT = Path(__file__).resolve().parents[1]
DANGER, DANGER_SOFT = "#b42318", "#fde7e5"  # --danger / --danger-soft
SOURCE = (
    "Nguồn: function/access-control.md, review/03-implementation-decisions.md, backend/apps/core/permissions.py. "
    "Sinh bằng project_document/diagrams/source/build.py."
)


# ---------------------------------------------------------------------------
# 1. Context diagram (DFD level 0, Gane-Sarson notation)
# ---------------------------------------------------------------------------

def context() -> Canvas:
    W, H = 1600, 1150
    c = Canvas(W, H, "Sơ đồ ngữ cảnh Vulntrack")
    c.header(
        "Sơ đồ ngữ cảnh",
        "Vulntrack được xem như một tiến trình duy nhất. Mỗi mũi tên là một luồng dữ liệu giữa hệ thống và một "
        "tác nhân bên ngoài; phần bên trong được mô tả ở sơ đồ use case và các sơ đồ luồng.",
    )

    sx0, sx1, sy0, sy1 = 620, 980, 190, 900
    cx, mid = (sx0 + sx1) / 2, (sy0 + sy1) / 2
    c.rect(sx0, sy0, sx1 - sx0, sy1 - sy0, stroke=INK, width=2, r=18)
    c.line((sx0, sy0 + 46), (sx1, sy0 + 46), color=INK, width=1.2, layer="nodes")
    c.line((sx0, sy1 - 50), (sx1, sy1 - 50), color=INK, width=1.2, layer="nodes")
    c.text(cx, sy0 + 23, "0", size=14, weight=600, fill=MUTED)
    c.text(cx, mid - 72, "Vulntrack", size=30, weight=600)
    summary = (
        "Quản lý Vulnerability theo application: báo cáo, minh chứng, phân công sửa lỗi, kiểm tra lại và "
        "xuất Excel theo engagement"
    )
    c.lines(cx, mid + 6, wrap(summary, 14.5, 400, 290), size=14.5, fill=INK_2, lh=21)
    c.text(cx, sy1 - 25, "Django 5.2 và PostgreSQL 17", size=12.5, fill=MUTED)

    def entity(x, y, name, sub, stroke, fill):
        return c.box(x, y, 230, name, sub=sub, stroke=stroke, fill=fill, size=15, weight=600, sub_size=12.5,
                     r=4, min_h=72)

    rows = (300, 545, 790)
    left = [
        ("guest", "Khách", "Người chưa có tài khoản",
         "Thông tin đăng ký, liên kết xác minh email, yêu cầu đặt lại mật khẩu",
         "Thông báo kiểm tra hộp thư, giống nhau dù email đã có tài khoản"),
        ("developer", "Developer", "dev_maintainer hoặc dev_viewer",
         "Bình luận, cập nhật tiến độ báo cáo được giao (In progress, In review)",
         "Báo cáo đã công bố, minh chứng, hạn xử lý, lịch sử trạng thái"),
        ("pentester", "Pentester", "Kiểm thử theo phân công",
         "Báo cáo nháp, minh chứng, phân công, kết quả retest, đổi trạng thái",
         "Engagement và phạm vi, báo cáo nội bộ kể cả bản nháp, tệp Excel"),
    ]
    right = [
        ("lead", "Lead", "Điều phối application được giao",
         "Sửa thông tin application, engagement, công bố báo cáo, phân công và hạn xử lý, thêm Developer",
         "Tổng quan theo mức độ, hàng chờ nháp, retest và quá hạn, tệp Excel"),
        ("admin", "Admin", "Quản trị toàn hệ thống",
         "Application, membership và owner, tài khoản, tag, lưu trữ và khôi phục",
         "Danh sách quản trị, nhật ký audit, tác động trước khi đổi quyền"),
    ]
    for side, items in (("left", left), ("right", right)):
        for (key, name, sub, inflow, outflow), y in zip(items, rows, strict=False):
            role = ROLES[key]
            if side == "left":
                node = entity(175, y, name, sub, role.color, role.soft)
                near, far = node.right, sx0
            else:
                node = entity(W - 175, y, name, sub, role.color, role.soft)
                near, far = node.left, sx1
            c.path([(near, y - 16), (far, y - 16)], color=role.color)
            c.path([(far, y + 16), (near, y + 16)], color=role.color)
            c.label((near + far) / 2, y - 25, inflow, max_width=285, valign="bottom")
            c.label((near + far) / 2, y + 25, outflow, max_width=285, valign="top")

    smtp = entity(W - 175, rows[2], "Máy chủ email (SMTP)", "Chuyển thư tới hộp thư người dùng; Mailpit khi phát triển",
                  INK_2, SURFACE_2)
    c.path([(sx1, rows[2]), (smtp.left, rows[2])])
    c.label((sx1 + smtp.left) / 2, rows[2] - 9,
            "Email xác minh, lời mời đặt mật khẩu, đặt lại mật khẩu, thông báo đăng ký trùng",
            max_width=285, valign="bottom")

    ops = entity(cx, 1010, "Người vận hành", "Triển khai, sao lưu, theo dõi", INK_2, SURFACE_2)
    c.path([(cx - 18, ops.top), (cx - 18, sy1)])
    c.path([(cx + 18, sy1), (cx + 18, ops.top)])
    my = (sy1 + ops.top) / 2
    c.label(cx - 30, my, "Cấu hình .env, migrate, nạp dữ liệu mẫu, lệnh sao lưu", anchor="end", max_width=230)
    c.label(cx + 30, my, "Bản sao lưu database và minh chứng, log, /healthz", anchor="start", max_width=230)

    ly = 985
    c.rect(60, ly - 13, 36, 26, fill=ROLES["guest"].soft, stroke=ROLES["guest"].color, r=3)
    c.text(108, ly, "Tác nhân bên ngoài", size=12.5, anchor="start")
    c.rect(60, ly + 25, 36, 26, stroke=INK, width=2, r=8)
    c.text(108, ly + 38, "Hệ thống, tiến trình 0", size=12.5, anchor="start")
    c.path([(60, ly + 76), (96, ly + 76)])
    c.text(108, ly + 76, "Luồng dữ liệu; chữ cạnh mũi tên là dữ liệu đi qua", size=12.5, anchor="start")
    c.note(1300, 1012, 420,
           "Luồng chung của mọi người dùng đã đăng nhập (đăng nhập, hồ sơ, chọn giao diện, tìm kiếm, bình luận) "
           "không vẽ lặp lại. Ảnh HTTPS trong Markdown do trình duyệt tải trực tiếp; server không tải URL do "
           "người dùng nhập.")
    c.footer(SOURCE)
    return c


# ---------------------------------------------------------------------------
# 2. Use case diagram
# ---------------------------------------------------------------------------

def uc(text, sub=None, link=True):
    return {"text": text, "sub": sub, "link": link}


USE_CASES = {
    "left": [
        ("guest", "Tài khoản (khách)", [
            (uc("Đăng ký tài khoản"), uc("Xác minh email", link=False), "«include»"),
            # Signing in is what a guest does to become a user, so it cannot sit with the signed-in group.
            uc("Đăng nhập"),
            uc("Đặt mật khẩu từ lời mời của Admin"),
            uc("Quên và đặt lại mật khẩu"),
        ]),
        ("developer", "Sửa lỗi được giao (Developer)", [
            uc("Cập nhật tiến độ báo cáo được giao",
               sub="bắt đầu xử lý, gửi kiểm tra lại;\nchỉ dev_maintainer được giao"),
        ]),
        ("user", "Mọi người dùng đã đăng nhập", [
            uc("Đăng xuất"),
            uc("Cập nhật hồ sơ, đổi mật khẩu"),
            uc("Chọn giao diện và mật độ"),
            uc("Xem trang chủ tổng quan"),
            uc("Tìm kiếm và lọc"),
            uc("Xem application, engagement, báo cáo", sub="Developer chỉ thấy báo cáo đã công bố"),
            uc("Bình luận, sửa bình luận của mình"),
            uc("Tải xuống minh chứng"),
        ]),
    ],
    "right": [
        ("admin", "Quản trị (Admin)", [
            uc("Quản lý application", sub="tạo, sửa, lưu trữ, khôi phục"),
            uc("Cấp, đổi, thu hồi membership và owner"),
            uc("Quản lý tài khoản", sub="tạo, gửi lời mời, đổi vai trò, vô hiệu hóa"),
            uc("Lưu trữ, khôi phục engagement"),
            uc("Quản lý tag"),
            uc("Xem nhật ký audit"),
        ]),
        ("lead", "Điều phối (Lead)", [
            uc("Sửa thông tin application", sub="tên, mô tả, đội phụ trách, mức quan trọng"),
            uc("Tạo, sửa engagement"),
            uc("Thêm, đổi, thu hồi Developer", sub="Maintainer hoặc Viewer"),
            uc("Sửa báo cáo đã đóng"),
            uc("Gỡ minh chứng của người khác"),
        ]),
        ("pentester", "Kiểm thử và xử lý báo cáo (Pentester)", [
            uc("Xem bản nháp, bình luận nội bộ"),
            uc("Tạo báo cáo nháp"),
            uc("Sửa báo cáo chưa đóng, gắn tag"),
            uc("Tải lên, gỡ minh chứng của mình"),
            uc("Phân công Developer, đặt hạn", sub="Pentester chỉ chọn dev_maintainer"),
            uc("Xuất Excel", sub="theo engagement hoặc theo bộ lọc"),
            # Last row: this pair sticks out toward the actor, so no association line may pass below it.
            (uc("Nhập Final comment", sub="khi đóng: Fixed, Won't fix", link=False),
             uc("Đổi trạng thái", sub="công bố, retest, đóng, mở lại"), "«extend»"),
        ]),
    ],
}

ACTOR_NOTES = {
    "guest": "chưa đăng nhập",
    "user": "tác nhân trừu tượng",
    "developer": "có membership",
    "admin": "toàn hệ thống",
    "lead": "có membership",
    "pentester": "app_role pentester",
}


def use_case() -> Canvas:
    W = 1580
    c = Canvas(W, 0, "Sơ đồ use case Vulntrack")
    c.header(
        "Sơ đồ use case",
        "Mũi tên tam giác rỗng là quan hệ kế thừa: vai trò con làm được mọi use case của vai trò cha. Admin bao "
        "trùm Lead, Lead bao trùm Pentester.\nNgười dùng là tác nhân trừu tượng gom các use case chung, không "
        "phải một vai trò: mỗi tài khoản là Developer, Pentester, Lead hoặc Admin.",
    )
    bx0, bx1, by0 = 205, 1375, 150
    packages = {"left": (230, 780), "right": (800, 1350)}
    single_w, pair_w, pair_dx = 344, 224, 142
    head, pad, row_gap, pkg_gap = 46, 16, 14, 22

    def items(row):
        return row[:2] if isinstance(row, tuple) else (row,)

    def row_h(row):
        found = items(row)
        width = pair_w if len(found) == 2 else single_w
        return max(ellipse_height(width, u["text"], u["sub"]) for u in found)

    def natural(column):
        return sum(
            head + sum(map(row_h, rows)) + row_gap * (len(rows) - 1) + pad for _, _, rows in column
        ) + pkg_gap * (len(column) - 1)

    top = by0 + 52
    col_h = max(natural(column) for column in USE_CASES.values())
    linked, centers, deps = {}, {}, []
    for side, column in USE_CASES.items():
        x0, x1 = packages[side]
        px = (x0 + x1) / 2
        slot = (col_h - natural(column)) / sum(len(rows) + 1 for _, _, rows in column)
        y = top
        for key, title, rows in column:
            role = ROLES[key]
            heights = [row_h(r) for r in rows]
            h = head + sum(heights) + (row_gap + slot) * (len(rows) - 1) + pad + 2 * slot
            c.rect(x0, y, x1 - x0, h, fill=role.soft, stroke=LINE, width=1, r=12, layer="zones")
            c.text(x0 + 18, y + 24, title, size=13.5, weight=600, anchor="start")
            ry = y + head + slot
            for row, rh in zip(rows, heights, strict=True):
                cy = ry + rh / 2
                found = items(row)
                if len(found) == 1:
                    placed = [(found[0], px)]
                    width = single_w
                else:
                    placed = [(found[0], px - pair_dx), (found[1], px + pair_dx)]
                    width = pair_w
                nodes = []
                for u, ux in placed:
                    node = c.ellipse(ux, cy, width, u["text"], sub=u["sub"], stroke=role.color)
                    nodes.append(node)
                    if u["link"]:
                        linked.setdefault(key, []).append(node)
                if len(found) == 2:
                    deps.append((nodes[0], nodes[1], row[2]))
                ry += rh + row_gap + slot
            centers[key] = y + h / 2
            y += h + pkg_gap

    bottom = top + col_h + 22
    c.rect(bx0, by0, bx1 - bx0, bottom - by0, stroke=INK_2, width=1.5, r=6, layer="back")
    c.text(bx0 + 24, by0 + 26, "Hệ thống Vulntrack", size=15, weight=600, anchor="start")

    for a, b, stereotype in deps:
        c.path([a.e(), b.w_()], dash="6 4", head="open", width=1.3)
        c.label((a.right + b.left) / 2, a.y - 10, stereotype, size=11.5, valign="bottom")

    lx, rx = 95, W - 95
    actors = {}
    for key in ("guest", "developer", "user", "admin", "lead", "pentester"):
        x = lx if key in ("guest", "developer", "user") else rx
        actors[key] = c.actor(x, centers[key] - 20, ROLES[key].name, ROLES[key], sub=ACTOR_NOTES[key])
    for key, nodes in linked.items():
        actor = actors[key]
        on_left = actor.x < W / 2
        hand = actor.hand("e" if on_left else "w")
        for node in nodes:
            # Ending on the ellipse's near extreme keeps every line clear of the ellipses stacked above and
            # below it (they all bulge no further toward the actor than that point).
            c.path([hand, node.w_() if on_left else node.e()], color=FAINT, width=1.2, head=None)

    def inherits(points):
        c.path(points, head="hollow", width=1.4, radius=12)

    dev, user = actors["developer"], actors["user"]
    admin, lead, pent = actors["admin"], actors["lead"], actors["pentester"]
    inherits([(dev.x, dev.y + 80), user.head_top])
    inherits([(admin.x, admin.y + 80), lead.head_top])
    inherits([(lead.x, lead.y + 80), pent.head_top])
    route_y = bottom + 34
    # x=24 keeps the climb clear of the abstract actor's caption.
    inherits([(pent.x, pent.y + 80), (pent.x, route_y), (24, route_y), (24, user.y), (user.x - 24, user.y)])

    ly = route_y + 52
    inherits([(60, ly), (118, ly)])
    c.text(132, ly, "Kế thừa toàn bộ use case của vai trò cha", size=12.5, anchor="start")
    c.path([(60, ly + 30), (118, ly + 30)], color=FAINT, width=1.2, head=None)
    c.text(132, ly + 30, "Tác nhân thực hiện use case", size=12.5, anchor="start")
    c.path([(60, ly + 60), (118, ly + 60)], dash="6 4", head="open", width=1.3)
    c.text(132, ly + 60, "«include» luôn đi kèm; «extend» chỉ xảy ra khi có điều kiện", size=12.5, anchor="start")
    c.note(1090, ly + 30, 880,
           "Sau khi đăng nhập, mỗi use case chỉ áp dụng trên application đang hoạt động mà người dùng có "
           "membership; Admin có phạm vi toàn hệ thống. Nhóm Kiểm thử và xử lý báo cáo cần app_role pentester với "
           "Pentester. Pentester không sửa báo cáo đã đóng, Admin và Lead thì được (DEC-10).")
    c.height = int(ly + 60 + 70)
    c.footer(SOURCE)
    return c


# ---------------------------------------------------------------------------
# 3. Main business flow (swimlanes)
# ---------------------------------------------------------------------------

def business_flow() -> Canvas:
    lanes = [("admin", 230, "Admin"), ("lead", 270, "Lead"), ("pentester", 270, "Pentester"),
             ("developer", 290, "Developer"), ("system", 270, "Hệ thống tự động")]
    x0, top, band, bottom = 50, 150, 46, 1815
    cx, bounds, x = {}, {}, x0
    for key, w, _ in lanes:
        bounds[key], cx[key] = (x, x + w), x + w / 2
        x += w
    c = Canvas(int(x + x0), 1880, "Luồng nghiệp vụ chính Vulntrack")
    c.header(
        "Sơ đồ luồng nghiệp vụ chính",
        "Một báo cáo đi từ lúc tạo application tới khi đóng và xuất Excel. Mỗi cột là một vai trò; ô nét đứt là "
        "việc hệ thống tự làm trong cùng giao dịch với bước bên trái nó.",
        max_width=1150,
    )
    for i, (key, w, name) in enumerate(lanes):
        lx0 = bounds[key][0]
        role = ROLES[key]
        c.rect(lx0, top + band, w, bottom - top - band, fill=SURFACE if i % 2 == 0 else "#fafbfc", r=0,
               layer="back")
        c.rect(lx0, top, w, band, fill=role.soft, r=0, layer="back")
        c.rect(lx0, top, w, 4, fill=role.color, r=0, layer="back")
        c.text(cx[key], top + band / 2 + 2, name, size=15, weight=600)
        if i:
            c.line((lx0, top), (lx0, bottom), color=LINE, layer="zones")
    c.rect(x0, top, x - x0, bottom - top, fill="none", stroke=LINE_STRONG, width=1.2, r=0, layer="zones")

    def step(lane, y, text, sub=None):
        w = min(230, bounds[lane][1] - bounds[lane][0] - 40)
        if lane == "system":
            return c.box(cx[lane], y, w, text, sub=sub, stroke=INK_2, fill=SURFACE_2, dash="5 4", stroke_width=1.3)
        return c.box(cx[lane], y, w, text, sub=sub, stroke=ROLES[lane].color)

    def flow(points):
        c.path(points)

    def effect(a, b):
        c.path([a.e(), b.w_()], dash="5 4", color=FAINT, width=1.3)

    def tag(x, y, text, anchor="start", valign="middle"):
        c.label(x, y, text, size=12, anchor=anchor, valign=valign, max_width=230)

    adm, led, pen, dev, sysl = (cx[k] for k in ("admin", "lead", "pentester", "developer", "system"))
    s0 = c.start(adm, 228)
    s1 = step("admin", 305, "Tạo application, cấp membership cho Lead, Pentester, Developer")
    s2 = step("lead", 410, "Tạo engagement:\ntên, phạm vi, thời gian")
    s3 = step("pentester", 510, "Kiểm thử, tạo hoặc bổ sung\nbáo cáo nháp, tải minh chứng")
    y3 = step("system", 510, "Cấp mã APP-NNN,\nlưu trạng thái Draft, ghi lịch sử")
    s4 = step("lead", 615, "Rà soát nội dung,\nmức độ, minh chứng")
    d1 = c.diamond(led, 720, 190, "Đạt yêu cầu?")
    s5 = step("lead", 830, "Công bố: Draft sang New")
    y5 = step("system", 830, "Developer có membership\nbắt đầu thấy báo cáo")
    s6 = step("lead", 940, "Phân công Developer,\nđặt hạn xử lý",
              sub="Hạn gợi ý theo mức độ; Pentester cũng phân công được")
    y6 = step("system", 940, "Nâng dev_viewer lên\ndev_maintainer nếu cần,\nghi audit")
    s7 = step("developer", 1050, "Nhận việc:\nNew sang In progress")
    s8 = step("developer", 1150, "Sửa lỗi,\ntrao đổi qua bình luận")
    s9 = step("developer", 1250, "Gửi kiểm tra lại:\nIn progress sang In review")
    s10 = step("pentester", 1355, "Retest,\ntải minh chứng retest")
    d2 = c.diamond(pen, 1460, 190, "Đã khắc phục?")
    s11 = step("pentester", 1570, "Đóng Fixed,\nnhập Final comment")
    y11 = step("system", 1570, "Lưu fixed_at và closed_at,\nghi lịch sử trạng thái")
    s12 = step("lead", 1680, "Xuất Excel\ntheo engagement", sub="Admin, Lead hoặc Pentester")
    y12 = step("system", 1680, "Tạo tệp .xlsx từ báo cáo\nđã công bố, ghi audit")
    end = c.end(led, 1770)

    flow([s0.s(), s1.n()])
    flow([s1.s(), (adm, s2.y), s2.w_()])
    flow([s2.s(), (led, s3.y), s3.w_()])
    flow([s3.s(), (pen, s4.y), s4.e()])
    flow([s4.s(), d1.n()])
    flow([d1.s(), s5.n()])
    tag(led + 10, (d1.bottom + s5.top) / 2, "Đạt")
    flow([d1.e(), (pen + 70, d1.y), (pen + 70, s3.bottom)])
    tag((d1.right + pen + 70) / 2, d1.y - 9, "Chưa đạt: góp ý bằng bình luận nội bộ", anchor="middle",
        valign="bottom")
    flow([s5.s(), s6.n()])
    flow([s6.s(), (led, s7.y), s7.w_()])
    flow([s7.s(), s8.n()])
    flow([s8.s(), s9.n()])
    flow([s9.s(), (dev, s10.y), s10.e()])
    flow([s10.s(), d2.n()])
    flow([d2.s(), s11.n()])
    tag(pen + 10, (d2.bottom + s11.top) / 2, "Đạt")
    loop_x = bounds["developer"][1] - 10
    flow([d2.e(), (loop_x, d2.y), (loop_x, s8.y), s8.e()])
    tag((d2.right + loop_x) / 2, d2.y - 9, "Chưa đạt: về In progress", anchor="middle", valign="bottom")
    flow([s11.s(), (pen, s11.bottom + 30), (led, s11.bottom + 30), s12.n()])
    flow([s12.s(), end.n()])
    for a, b in ((s3, y3), (s5, y5), (s6, y6), (s11, y11), (s12, y12)):
        effect(a, b)

    c.note(adm, 650, 190, "Admin làm được mọi bước của Lead và Pentester, trên mọi application.")
    c.note(adm, 1300, 190,
           "Trước khi đóng, nhóm xử lý có thể chọn Won't fix (chấp nhận rủi ro), cũng bắt buộc Final comment.")
    c.note(dev, 700, 214, "Developer chỉ thấy báo cáo từ khi công bố; không thấy bản nháp và bình luận nội bộ.")
    c.footer(SOURCE)
    return c


# ---------------------------------------------------------------------------
# 4. Vulnerability status lifecycle
# ---------------------------------------------------------------------------

def lifecycle() -> Canvas:
    W, H = 1620, 830
    c = Canvas(W, H, "Vòng đời trạng thái Vulnerability")
    c.header(
        "Vòng đời trạng thái Vulnerability",
        "Các bước chuyển thường gặp của một báo cáo. Đường xanh đậm là hai bước Developer được giao "
        "(dev_maintainer) tự làm; mọi bước khác do nhóm xử lý thực hiện.",
    )
    y, band_top, band_bottom = 370, 200, 560
    bands = [("Chưa công bố", 160, 340, SURFACE_2), ("Đang mở", 410, 1180, "#eef1fc"),
             ("Đã đóng", 1250, 1560, "#edf6f1")]
    for title, bx0, bx1, fill in bands:
        c.rect(bx0, band_top, bx1 - bx0, band_bottom - band_top, fill=fill, stroke=LINE, width=1, r=14,
               layer="zones")
        c.text(bx0 + 16, band_top + 22, title, size=13.5, weight=600, anchor="start")

    def bracket(bx0, bx1, by, text):
        c.path([(bx0, by + 8), (bx0, by), (bx1, by), (bx1, by + 8)], color=LINE_STRONG, head=None, radius=0,
               width=1.2, layer="back")
        c.label((bx0 + bx1) / 2, by - 4, text, size=12.5, valign="bottom", max_width=bx1 - bx0)

    bracket(160, 340, 174, "Chỉ nhóm nội bộ thấy")
    bracket(410, 1560, 174, "Đã công bố: Developer có membership thấy được")

    def state(x, sy, name, sub, w=160):
        return c.box(x, sy, w, name, sub=sub, size=15, weight=600, r=22, min_h=62, stroke=INK_2)

    draft = state(250, y, "Draft", "Bản nháp nội bộ", w=150)
    new = state(515, y, "New", "Đã công bố")
    prog = state(795, y, "In progress", "Đang sửa")
    review = state(1075, y, "In review", "Chờ kiểm tra lại")
    fixed = state(1430, y, "Fixed", "Đã khắc phục")
    wont = state(1430, 480, "Won't fix", "Chấp nhận rủi ro")

    proc, maint = INK_2, ROLES["developer"].color

    def move(points, label, lx, ly, *, color=proc, width=1.6, max_width=150, valign="bottom"):
        c.path(points, color=color, width=width)
        c.label(lx, ly, label, max_width=max_width, valign=valign)

    start = c.start(60, y)
    move([start.e(), draft.w_()], "Tạo báo cáo", (start.right + draft.left) / 2, y - 10, max_width=92)
    move([draft.e(), new.w_()], "Công bố", (draft.right + new.left) / 2, y - 10, max_width=96)
    move([new.e(), prog.w_()], "Bắt đầu xử lý", (new.right + prog.left) / 2, y - 10, color=maint, width=2.6,
         max_width=108)
    move([prog.e(), review.w_()], "Gửi kiểm tra lại", (prog.right + review.left) / 2, y - 10, color=maint,
         width=2.6, max_width=108)
    move([review.e(), fixed.w_()], "Retest đạt, Final comment bắt buộc", (review.right + fixed.left) / 2, y - 10,
         max_width=178)
    move([review.n(-30), (review.x - 30, 268), (prog.x + 30, 268), prog.n(30)], "Retest chưa đạt",
         (review.x + prog.x) / 2, 260)
    move([(1180, wont.y), wont.w_()], "Chấp nhận rủi ro, Final comment bắt buộc", (1180 + wont.left) / 2,
         wont.y + 10, max_width=156, valign="top")
    move([(fixed.x, band_bottom), (fixed.x, 618), (prog.x, 618), (prog.x, band_bottom)],
         "Mở lại: xóa Final comment, fixed_at và closed_at; lịch sử vẫn giữ",
         (fixed.x + prog.x) / 2, 628, max_width=520, valign="top")
    move([(470, band_bottom), (470, 600), (draft.x, 600), draft.s()],
         "Thu hồi về nháp: Developer không còn thấy", (470 + draft.x) / 2, 610, max_width=200, valign="top")
    c.text(795, 532, "Quá hạn: có hạn xử lý, còn mở và đã qua 23:59:59 ngày hạn (giờ Việt Nam)", size=12.5,
           fill=MUTED)

    ly = 712
    c.path([(48, ly), (108, ly)], color=maint, width=2.6)
    c.text(120, ly, "Developer được giao (dev_maintainer); nhóm xử lý cũng làm được", size=12.5, anchor="start")
    c.path([(48, ly + 30), (108, ly + 30)], color=proc, width=1.6)
    c.text(120, ly + 30, "Nhóm xử lý: Admin, Lead có membership, Pentester có app_role pentester", size=12.5,
           anchor="start")
    c.note(1225, ly + 15, 690,
           "Nhóm xử lý chuyển được giữa mọi cặp trạng thái; sơ đồ chỉ vẽ các bước thường gặp. Mỗi lần chuyển ghi "
           "một dòng vuln_status_logs. Nếu revision đã đổi, hệ thống trả 409 và giữ nội dung đang nhập.")
    c.footer(SOURCE)
    return c


# ---------------------------------------------------------------------------
# 5. Account onboarding and per-request access check
# ---------------------------------------------------------------------------

def access_flow() -> Canvas:
    W, H = 1580, 1640
    c = Canvas(W, H, "Luồng tài khoản và kiểm tra quyền Vulntrack")
    c.header(
        "Sơ đồ luồng tài khoản và kiểm tra quyền",
        "Bên trái: cách một người vào được workspace. Bên phải: các bước kiểm tra mà mọi yêu cầu đi qua trước khi "
        "đọc hoặc ghi dữ liệu.",
    )
    pt, pb = 150, 1585
    c.rect(40, pt, 890, pb - pt, fill="#fafbfc", stroke=LINE, width=1, r=14, layer="back")
    c.rect(960, pt, 580, pb - pt, fill="#fafbfc", stroke=LINE, width=1, r=14, layer="back")
    c.text(64, pt + 28, "Đăng ký, lời mời và đăng nhập", size=15, weight=600, anchor="start")
    c.text(984, pt + 28, "Kiểm tra trên mỗi yêu cầu", size=15, weight=600, anchor="start")

    guest, admin, user = ROLES["guest"], ROLES["admin"], ROLES["user"]

    def act(x, y, w, text, role, sub=None):
        return c.box(x, y, w, text, sub=sub, stroke=role.color)

    def auto(x, y, w, text, sub=None):
        return c.box(x, y, w, text, sub=sub, stroke=INK_2, fill=SURFACE_2, dash="5 4", stroke_width=1.3)

    def bad(x, y, w, text, sub=None):
        return c.box(x, y, w, text, sub=sub, stroke=DANGER, fill=DANGER_SOFT)

    def tag(x, y, text, anchor="start", valign="middle"):
        c.label(x, y, text, size=12, anchor=anchor, valign=valign, weight=600, max_width=120)

    f = c.path
    a, m, b = 220, 485, 745
    a0 = c.start(a, 210)
    c.text(a + 18, 210, "Khách tự đăng ký", size=12.5, anchor="start", fill=INK_2)
    b0 = c.start(b, 210)
    c.text(b + 18, 210, "Admin tạo tài khoản", size=12.5, anchor="start", fill=INK_2)
    a1 = act(a, 290, 230, "Điền form đăng ký: họ tên, username, email, mật khẩu", guest)
    a2 = c.diamond(a, 405, 210, "Email đã có\ntài khoản?")
    ay = auto(m, 405, 200, "Gửi email báo cho chủ email, không tạo tài khoản")
    a3 = auto(a, 520, 230, "Tạo Developer chưa xác minh, chưa có membership; gửi email xác minh")
    a4 = auto(a, 635, 230, "Hiện cùng một thông báo: kiểm tra hộp thư", sub="Không lộ email nào đã có tài khoản")
    a5 = act(a, 750, 230, "Mở liên kết xác minh\ntrong email", guest, sub="Liên kết có hạn 72 giờ")
    b1 = act(b, 290, 230, "Nhập username, email, họ tên, vai trò", admin)
    b2 = auto(b, 405, 230, "Gửi lời mời đặt mật khẩu", sub="Liên kết có hạn 72 giờ")
    b3 = act(b, 520, 230, "Người được mời đặt mật khẩu; email được xác minh cùng lúc", guest)
    m1 = act(m, 865, 250, "Đăng nhập bằng username hoặc email đã xác minh", user)
    m2 = c.diamond(m, 980, 230, "Thử sai quá 10 lần\ntrong 15 phút?")
    lock = bad(b, 980, 210, "Tạm khóa đăng nhập\n15 phút")
    lock_end = c.end(b, 1065)
    m3 = c.diamond(m, 1105, 230, "Mật khẩu đúng,\nemail đã xác minh?")
    err = bad(a, 1105, 210, "Báo lỗi", sub="Email chưa xác minh thì cho gửi lại email xác minh")
    m4 = auto(m, 1220, 250, "Tạo phiên đăng nhập 12 giờ")
    m5 = c.diamond(m, 1330, 230, "Đã có\nmembership?")
    empty = auto(a, 1330, 210, "Workspace trống", sub="Lead hoặc Admin thêm vào application bằng email")
    m6 = auto(m, 1445, 250, "Thấy application, engagement, báo cáo theo membership")
    m_end = c.end(m, 1535)

    f([a0.s(), a1.n()])
    f([a1.s(), a2.n()])
    f([a2.e(), ay.w_()])
    tag((a2.right + ay.left) / 2, a2.y - 8, "Có", anchor="middle", valign="bottom")
    f([a2.s(), a3.n()])
    tag(a + 10, (a2.bottom + a3.top) / 2, "Chưa")
    f([a3.s(), a4.n()])
    f([ay.s(), (m, a4.y), a4.e()])
    f([a4.s(), a5.n()])
    f([b0.s(), b1.n()])
    f([b1.s(), b2.n()])
    f([b2.s(), b3.n()])
    f([a5.s(), (a, m1.y - 12), m1.w_(-12)])
    f([b3.s(), (b, m1.y), m1.e()])
    f([m1.s(), m2.n()])
    f([m2.e(), lock.w_()])
    tag((m2.right + lock.left) / 2, m2.y - 8, "Có", anchor="middle", valign="bottom")
    f([lock.s(), lock_end.n()])
    f([m2.s(), m3.n()])
    tag(m + 10, (m2.bottom + m3.top) / 2, "Không")
    f([m3.w_(), err.e()])
    tag((m3.left + err.right) / 2, m3.y - 8, "Không", anchor="middle", valign="bottom")
    f([err.n(-60), (a - 60, m1.y + 12), m1.w_(12)])
    tag(a - 68, (err.top + m1.y) / 2 + 40, "Thử lại", anchor="end")
    f([m3.s(), m4.n()])
    tag(m + 10, (m3.bottom + m4.top) / 2, "Đúng")
    f([m4.s(), m5.n()])
    f([m5.w_(), empty.e()])
    tag((m5.left + empty.right) / 2, m5.y - 8, "Chưa", anchor="middle", valign="bottom")
    f([m5.s(), m6.n()])
    tag(m + 10, (m5.bottom + m6.top) / 2, "Có")
    f([m6.s(), m_end.n()])

    r, s = 1150, 1440
    r0 = c.start(r, 210)
    c.text(r + 18, 210, "Mỗi yêu cầu tới trang nghiệp vụ", size=12.5, anchor="start", fill=INK_2)
    r1 = c.diamond(r, 315, 250, "Phiên còn hợp lệ?")
    s1 = bad(s, 315, 170, "HTML: chuyển tới /login/; fetch: 401",
             sub="Phiên cũ mất hiệu lực khi tài khoản bị vô hiệu hóa hoặc đổi email")
    r2 = auto(r, 445, 260, "Lọc theo permissions.py",
              sub="Application đang hoạt động, có membership hoặc là Admin; Developer không thấy Draft")
    r3 = c.diamond(r, 565, 250, "Nằm trong\nphạm vi xem?")
    s3 = bad(s, 565, 170, "404", sub="Không tiết lộ tài nguyên có tồn tại")
    r4 = c.diamond(r, 685, 250, "Là thao tác ghi?")
    s4 = c.box(s, 685, 170, "Trả dữ liệu\nđã lọc quyền", stroke=INK_2)
    r5 = c.diamond(r, 805, 250, "AppAccess\ncho phép?")
    s5 = bad(s, 805, 170, "403", sub="Thấy được nhưng không đủ quyền ghi")
    r6 = auto(r, 925, 260, "Mở transaction, khóa bản ghi",
              sub="Theo thứ tự users, applications, engagements, vulnerabilities")
    r7 = c.diamond(r, 1045, 250, "revision\ncòn khớp?")
    s7 = bad(s, 1045, 170, "409", sub="Giữ nội dung đang nhập để người dùng tải lại")
    r8 = auto(r, 1165, 260, "Ghi dữ liệu, lịch sử trạng thái và audit trong cùng transaction")
    r9 = c.end(r, 1255)
    c.text(r + 22, 1255, "Thành công", size=12.5, anchor="start", fill=INK_2)

    f([r0.s(), r1.n()])
    for diamond, side_box, no_label in ((r1, s1, "Không"), (r3, s3, "Không"), (r4, s4, "Không"),
                                        (r5, s5, "Không"), (r7, s7, "Không")):
        f([diamond.e(), side_box.w_()])
        tag((diamond.right + side_box.left) / 2, diamond.y - 8, no_label, anchor="middle", valign="bottom")
    f([r1.s(), r2.n()])
    tag(r + 10, (r1.bottom + r2.top) / 2, "Có")
    f([r2.s(), r3.n()])
    f([r3.s(), r4.n()])
    tag(r + 10, (r3.bottom + r4.top) / 2, "Có")
    f([r4.s(), r5.n()])
    tag(r + 10, (r4.bottom + r5.top) / 2, "Có")
    f([r5.s(), r6.n()])
    tag(r + 10, (r5.bottom + r6.top) / 2, "Có")
    f([r6.s(), r7.n()])
    f([r7.s(), r8.n()])
    tag(r + 10, (r7.bottom + r8.top) / 2, "Có")
    f([r8.s(), r9.n()])

    lx, ly = 990, 1335
    c.text(lx, ly, "Ký hiệu", size=13.5, weight=600, anchor="start")
    samples = [
        (guest.color, SURFACE, None, "Khách hoặc người được mời thực hiện"),
        (admin.color, SURFACE, None, "Admin thực hiện"),
        (user.color, SURFACE, None, "Người dùng đã có tài khoản thực hiện"),
        (INK_2, SURFACE_2, "5 4", "Hệ thống tự làm"),
        (DANGER, DANGER_SOFT, None, "Kết quả từ chối"),
    ]
    for i, (stroke, fill, dash, text) in enumerate(samples):
        sy = ly + 34 + i * 32
        c.rect(lx, sy - 11, 40, 22, fill=fill, stroke=stroke, width=1.5, r=5, dash=dash)
        c.text(lx + 54, sy, text, size=12.5, anchor="start")
    dy = ly + 34 + len(samples) * 32
    c.layers["nodes"].append(
        f'<polygon points="{lx + 20},{dy - 12} {lx + 40},{dy} {lx + 20},{dy + 12} {lx},{dy}" fill="{SURFACE}" '
        f'stroke="{INK_2}" stroke-width="1.5"/>'
    )
    c.text(lx + 54, dy, "Điều kiện rẽ nhánh", size=12.5, anchor="start")
    c.footer(SOURCE)
    return c


DIAGRAMS = {
    "01-context": context,
    "02-use-case": use_case,
    "03-business-flow": business_flow,
    "04-vulnerability-lifecycle": lifecycle,
    "05-account-access-flow": access_flow,
    "06-database-erd": erd,
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--svg-only", action="store_true", help="bỏ qua bước xuất PNG")
    parser.add_argument("--scale", type=float, default=2, help="hệ số phóng của PNG (mặc định 2)")
    args = parser.parse_args()

    rendered = []
    for name, build in DIAGRAMS.items():
        canvas = build()
        path = canvas.save(OUT / f"{name}.svg")
        rendered.append((path, canvas.width, canvas.height))
        print(f"SVG  {path.relative_to(OUT.parents[1])}  {canvas.width}x{canvas.height}")
    if not args.svg_only:
        for png in render_png(rendered, scale=args.scale):
            print(f"PNG  {png.relative_to(OUT.parents[1])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
