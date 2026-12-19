"""Build function/docs.html: every role and page spec in one self-contained HTML file.

    python3 project_document/function/build_docs.py          # write docs.html
    python3 project_document/function/build_docs.py --check  # exit 1 if docs.html is out of date

Sources are roles/*.md and pages/*.md next to this script; edit those, never docs.html.
Links between them become in-page anchors; links to other files stay relative so they still
open from the repository. CSS, JS and the Be Vietnam Pro font are embedded, so the page opens
straight from disk with no server or network. Needs markdown-it-py (a backend dependency).
"""

import base64
import html
import os
import re
import sys
import unicodedata
from pathlib import Path
from urllib.parse import unquote

from markdown_it import MarkdownIt

HERE = Path(__file__).resolve().parent
OUT = HERE / "docs.html"
FONTS = HERE.parents[1] / "backend" / "static" / "vulntrack" / "fonts"
TOKENS_CSS = FONTS.parent / "css" / "tokens.css"

ROLE_ORDER = ["admin", "lead", "pentester", "developer"]
# Reading order for pages: sign-in and everyday screens first, admin screens last. Pages missing
# from this list are appended alphabetically, so a new spec file still shows up.
PAGE_ORDER = [
    "authentication", "quick-guide", "home", "search", "vulnerabilities", "vulnerability-details",
    "engagements", "engagement-details", "application-details", "profile",
    "admin", "manage-users", "manage-applications", "manage-engagements", "manage-vulnerabilities",
]
GROUPS = [("roles", "role", "Vai trò", ROLE_ORDER), ("pages", "page", "Trang", PAGE_ORDER)]
RELATED = [("README.md", "Tổng quan đặc tả"), ("access-control.md", "Phân quyền và vòng đời Vulnerability"),
           ("database-and-acceptance.md", "Đối chiếu database và tiêu chí nghiệm thu")]
FONT_WEIGHTS = {"400", "600"}


class Doc:
    def __init__(self, path, prefix, group):
        self.path = path.relative_to(HERE)
        self.id = f"{prefix}-{path.stem}"
        self.group = group
        self.source = path.read_text(encoding="utf-8")
        first = next((line for line in self.source.splitlines() if line.startswith("# ")), path.stem)
        self.title = first.removeprefix("# ").strip()
        # Role files are titled "Admin · Chức năng và use case"; the nav only needs the role.
        self.nav_title = self.title.split(" · ")[0] if prefix == "role" else self.title
        self.body = ""


def slug(text):
    """GitHub-style heading anchor: lower case, punctuation dropped, spaces to hyphens."""
    text = unicodedata.normalize("NFC", text).strip().lower()
    return re.sub(r"\s", "-", re.sub(r"[^\w\- ]", "", text))


def collect():
    docs = []
    for folder, prefix, group, order in GROUPS:
        files = {p.stem: p for p in (HERE / folder).glob("*.md")}
        for stem in [s for s in order if s in files] + sorted(set(files) - set(order)):
            docs.append(Doc(files[stem], prefix, group))
    return docs


def plain_text(inline):
    return "".join(child.content for child in inline.children or [] if child.type in ("text", "code_inline"))


def make_renderer():
    md = MarkdownIt("commonmark", {"html": False}).enable(["table", "strikethrough"])
    md.add_render_rule("table_open", lambda self, tokens, idx, options, env: '<div class="table-wrap"><table>\n')
    md.add_render_rule("table_close", lambda self, tokens, idx, options, env: "</table></div>\n")
    return md


def rewrite_href(href, doc, by_path):
    """Map a link written for GitHub to one that works inside docs.html."""
    if re.match(r"^[a-z][a-z0-9+.-]*:", href, re.I) or href.startswith("//"):
        return href, True
    path, _, fragment = href.partition("#")
    fragment = unquote(fragment)
    if not path:
        return f"#{doc.id}--{slug(fragment)}", False
    target = (HERE / doc.path.parent / unquote(path)).resolve()
    try:
        key = target.relative_to(HERE)
    except ValueError:
        key = None
    if key in by_path:
        anchor = by_path[key].id + (f"--{slug(fragment)}" if fragment else "")
        return f"#{anchor}", False
    relative = os.path.relpath(target, OUT.parent).replace(os.sep, "/")
    return relative + (f"#{fragment}" if fragment else ""), False


def render(doc, md, by_path, ids):
    tokens = md.parse(doc.source)
    seen = {}
    for index, token in enumerate(tokens):
        if token.type in ("heading_open", "heading_close"):
            level = int(token.tag[1])
            token.tag = f"h{min(level + 1, 6)}"  # the doc's H1 becomes the section's H2
            if token.type == "heading_open" and level > 1:
                base = f"{doc.id}--{slug(plain_text(tokens[index + 1]))}"
                seen[base] = seen.get(base, 0) + 1
                anchor = base if seen[base] == 1 else f"{base}-{seen[base] - 1}"
                token.attrSet("id", anchor)
                ids.add(anchor)
        if token.type == "inline":
            for child in token.children or []:
                if child.type == "link_open":
                    href, external = rewrite_href(child.attrGet("href"), doc, by_path)
                    child.attrSet("href", href)
                    if external:
                        child.attrSet("target", "_blank")
                        child.attrSet("rel", "noopener")
    # The section header carries the title, so drop the rendered H1 and keep the rest.
    body = md.renderer.render(tokens, md.options, {})
    return re.sub(r"^<h2>.*?</h2>\n", "", body, count=1)


def embedded_fonts():
    css = TOKENS_CSS.read_text(encoding="utf-8")
    rules = []
    for rule in re.findall(r"@font-face \{.*?\}", css, re.S):
        weight = re.search(r"font-weight: (\d+)", rule).group(1)
        if weight not in FONT_WEIGHTS:
            continue
        name = re.search(r'url\("\.\./fonts/([^"]+)"\)', rule).group(1)
        data = base64.b64encode((FONTS / name).read_bytes()).decode()
        rules.append(rule.replace(f'url("../fonts/{name}")', f'url("data:font/woff2;base64,{data}")'))
    return "\n".join(rules)


def nav(docs):
    parts = []
    for _, _, group, _ in GROUPS:
        items = "".join(
            f'<li><a href="#{d.id}" data-doc="{d.id}">{html.escape(d.nav_title)}</a></li>'
            for d in docs if d.group == group
        )
        parts.append(f'<div class="side__group"><h2>{group}</h2><ol>{items}</ol></div>')
    return "\n".join(parts)


def articles(docs):
    return "\n".join(
        f'<article class="doc" id="{d.id}" aria-labelledby="{d.id}-title">\n'
        f'<p class="doc__path"><span>{d.group}</span> {html.escape(d.path.as_posix())}</p>\n'
        f'<h2 class="doc__title" id="{d.id}-title">{html.escape(d.title)}</h2>\n'
        f'{d.body}'
        f'<p class="doc__top"><a href="#top">Về đầu trang</a></p>\n</article>'
        for d in docs
    )


def build():
    docs = collect()
    by_path = {d.path: d for d in docs}
    md = make_renderer()
    ids = {"top"} | {d.id for d in docs}
    for doc in docs:
        doc.body = render(doc, md, by_path, ids)
        ids.add(f"{doc.id}-title")
    page = TEMPLATE
    for key, value in {
        "FONTS": embedded_fonts(),
        "NAV": nav(docs),
        "ARTICLES": articles(docs),
        "ROLE_COUNT": str(sum(d.group == "Vai trò" for d in docs)),
        "PAGE_COUNT": str(sum(d.group == "Trang" for d in docs)),
        "RELATED": "".join(f'<li><a href="{href}">{html.escape(label)}</a> <code>{href}</code></li>'
                           for href, label in RELATED),
    }.items():
        page = page.replace(f"@@{key}@@", value)
    broken = sorted({h for h in re.findall(r'href="#([^"]+)"', page)} - ids)
    return page, broken


TEMPLATE = """<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="generator" content="project_document/function/build_docs.py">
<title>Đặc tả chức năng | Vulntrack</title>
<style>
@@FONTS@@
:root {
  color-scheme: light;
  --bg: #eceff3; --surface: #ffffff; --surface-2: #f5f7fa; --sunken: #e3e8ee;
  --ink: #142033; --ink-2: #364357; --muted: #5d6a7c; --faint: #8a95a5;
  --line: #d5dbe3; --line-strong: #b6c0cd;
  --accent: #2b45c4; --accent-soft: #e3e8fb; --accent-line: #b9c4f3; --code-bg: #f1f3f7;
  --font: "Be Vietnam Pro", system-ui, -apple-system, "Segoe UI", sans-serif;
  --mono: ui-monospace, "SFMono-Regular", Menlo, Consolas, monospace;
  --top-h: 56px;
}
:root[data-theme="dark"] {
  color-scheme: dark;
  --bg: #0f151d; --surface: #18212c; --surface-2: #1d2734; --sunken: #121a23;
  --ink: #e6ecf3; --ink-2: #c3cddb; --muted: #8e9bac; --faint: #66748a;
  --line: #2a3646; --line-strong: #3b4a5e;
  --accent: #8aa9ff; --accent-soft: #232f48; --accent-line: #3c4f7c; --code-bg: #121a23;
}
* { box-sizing: border-box; }
html { scroll-padding-top: calc(var(--top-h) + 16px); }
body { margin: 0; background: var(--bg); color: var(--ink); font: 15px/1.6 var(--font); }
a { color: var(--accent); text-underline-offset: 2px; }
code { font-family: var(--mono); font-size: .88em; background: var(--code-bg); border: 1px solid var(--line);
  border-radius: 5px; padding: 1px 5px; overflow-wrap: anywhere; }
:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }

.top { position: sticky; top: 0; z-index: 10; height: var(--top-h); display: flex; align-items: center; gap: 14px;
  padding: 0 24px; background: color-mix(in srgb, var(--bg) 90%, transparent); backdrop-filter: blur(8px);
  border-bottom: 1px solid var(--line); }
.brand { display: flex; align-items: center; gap: 10px; color: var(--ink); font-weight: 600; text-decoration: none; }
.brand__mark { width: 28px; height: 28px; border-radius: 8px; display: grid; place-items: center;
  background: var(--ink); color: var(--bg); }
.brand__mark svg { width: 17px; height: 17px; fill: none; stroke: currentColor; stroke-width: 2;
  stroke-linecap: round; stroke-linejoin: round; }
.top__title { color: var(--muted); }
.top__theme { margin-left: auto; min-height: 34px; padding: 0 12px; border: 1px solid var(--line); border-radius: 8px;
  background: var(--surface); color: var(--ink-2); font: inherit; font-size: 13px; cursor: pointer; }
.top__theme:hover { border-color: var(--line-strong); color: var(--ink); }

.layout { display: grid; grid-template-columns: 280px minmax(0, 1fr); max-width: 1400px; margin: 0 auto; }
.side { position: sticky; top: var(--top-h); align-self: start; height: calc(100vh - var(--top-h)); overflow-y: auto;
  padding: 20px 16px 40px 24px; border-right: 1px solid var(--line); }
.side__search { display: block; margin-bottom: 6px; }
.side__search input { width: 100%; min-height: 38px; padding: 0 12px; border: 1px solid var(--line-strong);
  border-radius: 8px; background: var(--surface); color: var(--ink); font: inherit; font-size: 14px; }
.side__count { margin: 0 0 8px; color: var(--muted); font-size: 12px; }
.side__group h2 { margin: 18px 0 6px; padding: 0 10px; color: var(--muted); font-size: 12px; font-weight: 600; }
.side__group ol { list-style: none; margin: 0; padding: 0; }
.side__group a { display: block; padding: 6px 10px; border-radius: 6px; color: var(--ink-2);
  font-size: 14px; text-decoration: none; }
.side__group a:hover { background: var(--surface-2); color: var(--ink); }
.side__group a[aria-current="true"] { background: var(--accent-soft); color: var(--ink);
  box-shadow: inset 3px 0 0 var(--accent); }
.side li[hidden] { display: none; }

.docs { min-width: 0; padding: 28px 32px 80px; display: flex; flex-direction: column; gap: 20px; }
.intro, .doc { background: var(--surface); border: 1px solid var(--line); border-radius: 14px; padding: 26px 30px; }
.intro h1 { margin: 0 0 6px; font-size: 28px; line-height: 1.25; letter-spacing: -0.01em; }
.intro p { margin: 0 0 12px; color: var(--ink-2); max-width: 75ch; }
.intro ul { margin: 0; padding-left: 20px; color: var(--ink-2); }
.intro__stats { display: flex; gap: 28px; margin: 18px 0; }
.intro__stats div { display: flex; flex-direction: column; }
.intro__stats b { font-size: 26px; line-height: 1.1; font-variant-numeric: tabular-nums; }
.intro__stats span { color: var(--muted); font-size: 13px; }
.doc__path { display: flex; gap: 8px; align-items: center; margin: 0 0 4px; color: var(--muted);
  font-family: var(--mono); font-size: 12px; }
.doc__path span { font-family: var(--font); padding: 1px 8px; border-radius: 999px;
  background: var(--sunken); color: var(--ink-2); }
.doc__title { margin: 0 0 14px; font-size: 24px; line-height: 1.3; letter-spacing: -0.01em; }
.doc h3 { margin: 26px 0 8px; font-size: 18px; }
.doc h4 { margin: 20px 0 6px; font-size: 16px; }
.doc p, .doc ul, .doc ol { max-width: 80ch; }
.doc li + li { margin-top: 4px; }
.doc__top { margin: 22px 0 0; font-size: 13px; }
.doc[hidden] { display: none; }
.table-wrap { overflow-x: auto; margin: 14px 0; border: 1px solid var(--line); border-radius: 10px; }
table { width: 100%; border-collapse: collapse; font-size: 14px; }
th, td { padding: 9px 12px; text-align: left; vertical-align: top; border-bottom: 1px solid var(--line); }
th { background: var(--surface-2); font-weight: 600; white-space: nowrap; }
tr:last-child td { border-bottom: 0; }
td:first-child { white-space: nowrap; }
.empty { padding: 26px 30px; border: 1px dashed var(--line-strong); border-radius: 14px; color: var(--muted); }

@media (max-width: 900px) {
  .layout { grid-template-columns: minmax(0, 1fr); }
  .side { position: static; height: auto; border-right: 0; border-bottom: 1px solid var(--line); padding: 16px; }
  .docs { padding: 16px 12px 60px; }
  .intro, .doc { padding: 20px 18px; }
  .top__title { display: none; }
}
@media print {
  .top, .side, .doc__top, .top__theme { display: none; }
  .layout { display: block; }
  .doc, .intro { border: 0; padding: 0; break-before: page; }
  body { background: #fff; }
}
</style>
</head>
<body>
<header class="top">
  <a class="brand" href="#top"><span class="brand__mark"><svg viewBox="0 0 24 24" aria-hidden="true">
    <path d="M12 3 4.5 6v6c0 4.5 3.2 7.8 7.5 9 4.3-1.2 7.5-4.5 7.5-9V6z"/>
    <path d="m9 12 2 2 4-4"/></svg></span>Vulntrack</a>
  <span class="top__title">Đặc tả chức năng</span>
  <button class="top__theme" type="button" id="theme-toggle">Giao diện tối</button>
</header>
<div class="layout">
  <nav class="side" aria-label="Mục lục tài liệu">
    <div class="side__search"><input type="search" id="filter" aria-label="Lọc tài liệu"
      placeholder="Lọc theo nội dung, ví dụ: retest" autocomplete="off"></div>
    <p class="side__count" id="filter-count" aria-live="polite"></p>
@@NAV@@
  </nav>
  <main class="docs">
    <section class="intro" id="top">
      <h1>Đặc tả chức năng Vulntrack</h1>
      <p>Toàn bộ use case theo vai trò và hành vi từng trang, gộp từ <code>project_document/function/roles</code> và
      <code>project_document/function/pages</code>. Trang này được sinh tự động: sửa tệp <code>.md</code> gốc
      rồi chạy <code>python3 project_document/function/build_docs.py</code>.</p>
      <div class="intro__stats"><div><b>@@ROLE_COUNT@@</b><span>vai trò</span></div>
        <div><b>@@PAGE_COUNT@@</b><span>trang</span></div></div>
      <p>Tài liệu liên quan, mở từ thư mục dự án:</p>
      <ul>@@RELATED@@</ul>
    </section>
@@ARTICLES@@
    <p class="empty" id="filter-empty" hidden>Không có tài liệu nào khớp. Thử từ khóa khác, có thể gõ không dấu.</p>
  </main>
</div>
<script>
(function () {
  var root = document.documentElement;
  var toggle = document.getElementById("theme-toggle");
  var stored = null;
  try { stored = localStorage.getItem("vt-docs-theme"); } catch (e) {}
  function apply(theme) {
    root.dataset.theme = theme;
    toggle.textContent = theme === "dark" ? "Giao diện sáng" : "Giao diện tối";
  }
  apply(stored || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"));
  toggle.addEventListener("click", function () {
    var next = root.dataset.theme === "dark" ? "light" : "dark";
    apply(next);
    try { localStorage.setItem("vt-docs-theme", next); } catch (e) {}
  });

  // Filter: accent-insensitive, so "dang nhap" finds "Đăng nhập".
  function fold(text) {
    return text.normalize("NFD").replace(/[\\u0300-\\u036f]/g, "").replace(/đ/g, "d").replace(/Đ/g, "D").toLowerCase();
  }
  var docs = Array.prototype.slice.call(document.querySelectorAll(".doc"));
  var index = docs.map(function (doc) { return fold(doc.textContent); });
  var links = {};
  document.querySelectorAll(".side a[data-doc]").forEach(function (a) { links[a.dataset.doc] = a; });
  var input = document.getElementById("filter");
  var count = document.getElementById("filter-count");
  var empty = document.getElementById("filter-empty");
  input.addEventListener("input", function () {
    var words = fold(input.value).split(/\\s+/).filter(Boolean);
    var shown = 0;
    docs.forEach(function (doc, i) {
      var match = words.every(function (w) { return index[i].indexOf(w) !== -1; });
      doc.hidden = !match;
      links[doc.id].parentNode.hidden = !match;
      if (match) shown += 1;
    });
    count.textContent = words.length ? shown + " / " + docs.length + " tài liệu khớp" : "";
    empty.hidden = shown !== 0;
  });

  // Mark the section being read in the side list.
  if ("IntersectionObserver" in window) {
    var current = null;
    var observer = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (!entry.isIntersecting) return;
        if (current) current.removeAttribute("aria-current");
        current = links[entry.target.id];
        current.setAttribute("aria-current", "true");
      });
    }, { rootMargin: "-20% 0px -70% 0px" });
    docs.forEach(function (doc) { observer.observe(doc); });
  }
})();
</script>
</body>
</html>
"""


def main():
    page, broken = build()
    if broken:
        print("Liên kết nội bộ không tìm thấy đích:", ", ".join(broken), file=sys.stderr)
        return 2
    if "--check" in sys.argv:
        if not OUT.exists() or OUT.read_text(encoding="utf-8") != page:
            print(f"{OUT.relative_to(HERE.parents[1])} chưa cập nhật; chạy build_docs.py.", file=sys.stderr)
            return 1
        print("docs.html đã cập nhật.")
        return 0
    OUT.write_text(page, encoding="utf-8")
    print(f"Đã ghi {OUT.relative_to(HERE.parents[1])} ({len(page) // 1024} KB).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
