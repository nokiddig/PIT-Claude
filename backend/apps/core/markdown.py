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


def attachment_ids(*texts):
    ids = set()
    for text in texts:
        ids.update(m.lower() for m in ATTACHMENT_REF_RE.findall(text or ""))
    return ids
