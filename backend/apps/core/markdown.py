"""Markdown pipeline shared by previews and detail pages (spec: one parser + sanitizer).

markdown-it-py renders CommonMark with raw HTML disabled; image sources are restricted to
HTTPS or this system's attachment endpoint; nh3 then sanitizes the HTML as defence in depth.
The server never fetches user-supplied URLs.
"""

import re

import nh3
from markdown_it import MarkdownIt

ATTACHMENT_SRC_RE = re.compile(r"^/attachments/([0-9a-fA-F-]{36})/content$")
ATTACHMENT_REF_RE = re.compile(r"/attachments/([0-9a-fA-F-]{36})/content")

ALLOWED_TAGS = {
    "p", "br", "hr", "h1", "h2", "h3", "h4", "h5", "h6", "strong", "em", "del", "s", "code", "pre",
    "blockquote", "ul", "ol", "li", "a", "img", "table", "thead", "tbody", "tr", "th", "td",
}
ALLOWED_ATTRIBUTES = {
    "a": {"href", "title"},
    "img": {"src", "alt", "title"},
    "code": {"class"},
    "th": {"style"},
    "td": {"style"},
    "ol": {"start"},
}


def is_allowed_image_src(src):
    return src.startswith("https://") or bool(ATTACHMENT_SRC_RE.match(src))


def _build_parser():
    md = MarkdownIt("commonmark", {"html": False, "linkify": False, "typographer": False})
    md.enable(["table", "strikethrough"])

    default_image = md.renderer.rules.get("image")

    def render_image(renderer, tokens, idx, options, env):
        token = tokens[idx]
        src = token.attrGet("src") or ""
        if not is_allowed_image_src(src):
            alt = token.content or "ảnh"
            return f'<em class="md-blocked">[Ảnh bị chặn: {md.utils.escapeHtml(alt)} (chỉ nhận HTTPS)]</em>'
        return default_image(tokens, idx, options, env)

    md.add_render_rule("image", render_image)
    return md


_parser = _build_parser()


def _attribute_filter(tag, attr, value):
    if tag == "img" and attr == "src":
        return value if is_allowed_image_src(value) else None
    if tag == "code" and attr == "class":
        return value if re.fullmatch(r"language-[\w+-]{1,30}", value) else None
    if attr == "style":
        return value if re.fullmatch(r"text-align:\s*(left|right|center)", value) else None
    return value


def render(text):
    if not text:
        return ""
    html = _parser.render(text)
    return nh3.clean(
        html,
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRIBUTES,
        attribute_filter=_attribute_filter,
        url_schemes={"https", "http", "mailto"},
        link_rel="noopener noreferrer nofollow",
        set_tag_attribute_values={"img": {"referrerpolicy": "no-referrer", "loading": "lazy"}},
    )


def _inline_text(children):
    parts, links = [], []
    for tok in children or ():
        if tok.type in ("text", "text_special", "code_inline"):
            parts.append(tok.content)
        elif tok.type == "softbreak":
            parts.append(" ")  # the preview joins soft line breaks into one line
        elif tok.type == "hardbreak":
            parts.append("\n")
        elif tok.type == "image":
            parts.append(f"[Ảnh: {tok.content}]" if tok.content else "[Ảnh]")
        elif tok.type == "link_open":
            links.append((len(parts), tok.attrGet("href") or ""))
        elif tok.type == "link_close" and links:
            start, href = links.pop()
            # A file has no clickable link, so keep the target unless the text already shows it.
            if href.startswith(("https://", "http://")) and href != "".join(parts[start:]):
                parts.append(f" ({href})")
    return "".join(parts)


def to_plain_text(text):
    """What the preview shows, as plain text without Markdown syntax (for Excel cells and other exports)."""
    if not text:
        return ""
    lines, lists, row = [], [], None
    marker, gap = None, False
    indent = "   "

    def emit(block):
        nonlocal marker, gap
        if gap and lines:
            lines.append("")
        gap = False
        depth = len(lists)
        rest = indent * depth
        first = f"{indent * (depth - 1)}{marker} " if marker else rest
        marker = None
        for i, line in enumerate(block.split("\n")):
            lines.append((first if i == 0 else rest) + line)

    for tok in _parser.parse(text):
        kind = tok.type
        if kind == "bullet_list_open":
            lists.append(None)
        elif kind == "ordered_list_open":
            lists.append(int(tok.attrGet("start") or 1))
        elif kind in ("bullet_list_close", "ordered_list_close"):
            lists.pop()
        elif kind == "list_item_open":
            number = lists[-1]
            marker = "•" if number is None else f"{number}."
            if number is not None:
                lists[-1] = number + 1
        elif kind == "list_item_close":
            marker = None  # an empty item must not lend its bullet to the next block
        elif kind == "tr_open":
            row = []
        elif kind == "tr_close":
            emit(" | ".join(row))
            row = None
        elif kind == "inline":
            content = _inline_text(tok.children)
            if row is not None:
                row.append(content)
            else:
                emit(content)
        elif kind in ("fence", "code_block"):
            emit(tok.content.rstrip("\n"))
        # Top-level blocks are separated by a blank line, as the preview separates them with a margin.
        if tok.level == 0 and (tok.nesting == -1 or kind in ("fence", "code_block", "hr")):
            gap = True
    return "\n".join(line.rstrip() for line in lines).strip("\n")


def attachment_ids(*texts):
    ids = set()
    for text in texts:
        ids.update(m.lower() for m in ATTACHMENT_REF_RE.findall(text or ""))
    return ids
