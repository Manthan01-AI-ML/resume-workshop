"""Render saved resume sections as an editable DOCX or a text PDF."""

from dataclasses import dataclass
from html import escape
from io import BytesIO
import re

from docx import Document
from docx.shared import Mm, Pt, RGBColor
import pymupdf

from parsing import BULLET


@dataclass(frozen=True)
class Layout:
    margin_x: int
    margin_y: int
    body_size: float
    paragraph_gap: int
    heading_size: float
    heading_top: int
    heading_bottom: int
    title_size: int
    title_gap: int


STANDARD = Layout(
    margin_x=51, margin_y=45, body_size=10.5, paragraph_gap=4,
    heading_size=13, heading_top=11, heading_bottom=5, title_size=22, title_gap=7,
)
COMPACT = Layout(
    margin_x=28, margin_y=18, body_size=9.5, paragraph_gap=0,
    heading_size=11.5, heading_top=4, heading_bottom=2, title_size=17, title_gap=4,
)
STYLES = {"title": "Title", "heading": "Heading 1", "bullet": "List Bullet", "text": "Normal"}


def document_lines(sections):
    for index, section in enumerate(sections):
        text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", section["text"])
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        if not lines:
            continue
        if index == 0 and section["title"] == "Resume details" and len(lines[0].split()) <= 12 and not BULLET.match(lines[0]):
            yield "title", lines.pop(0)
        else:
            yield "heading", section["title"]
        for line in lines:
            marker = BULLET.match(line)
            yield ("bullet", line[marker.end():]) if marker else ("text", line)


def pdf_markup(lines):
    tags = {"title": ("h1", ""), "heading": ("h2", ""), "bullet": ("p", "• "), "text": ("p", "")}
    fragments = []
    for kind, text in lines:
        tag, prefix = tags[kind]
        # Split Latin ligature runs so copied text and email addresses keep their spelling.
        selectable = re.sub(r"f(?=[fil])", "<span>f</span>", escape(text))
        fragments.append(f'<{tag} class="{kind}">{prefix}{selectable}</{tag}>')
    return "".join(fragments)


def pdf_story(markup, layout):
    compact_css = "margin: 0; line-height: 1.12;" if layout is COMPACT else ""
    css = f"""
        body {{ font-family: sans-serif; font-size: {layout.body_size}pt; color: #202936; {compact_css} }}
        h1, h2 {{ color: #152C5B; page-break-after: avoid; }}
        h1 {{ font-size: {layout.title_size}pt; margin: 0 0 {layout.title_gap}pt; }}
        h2 {{ font-size: {layout.heading_size}pt; margin: {layout.heading_top}pt 0 {layout.heading_bottom}pt; }}
        p {{ margin: 0 0 {layout.paragraph_gap}pt; }}
        .bullet {{ margin-left: 10pt; text-indent: -10pt; padding-left: 10pt; }}
    """
    return pymupdf.Story(markup, user_css=css)


def page_box(layout):
    media = pymupdf.paper_rect("a4")
    return media, media + (layout.margin_x, layout.margin_y, -layout.margin_x, -layout.margin_y)


def export_layout(markup, prefer_one_page):
    if not prefer_one_page:
        return STANDARD
    for layout in (STANDARD, COMPACT):
        _, content = page_box(layout)
        # Leave room for the editable format's font and list indentation.
        more, _ = pdf_story(markup, layout).place(content + (0, 0, -8, -14))
        if not more:
            return layout
    return STANDARD


def resume_docx(sections, prefer_one_page=False):
    lines = list(document_lines(sections))
    layout = export_layout(pdf_markup(lines), prefer_one_page) if prefer_one_page else STANDARD
    document = Document()
    page = document.sections[0]
    page.page_width, page.page_height = Mm(210), Mm(297)
    page.left_margin = page.right_margin = Pt(layout.margin_x)
    page.top_margin = page.bottom_margin = Pt(layout.margin_y)
    for style, size, space in [
        ("Normal", layout.body_size, layout.paragraph_gap),
        ("List Bullet", layout.body_size, layout.paragraph_gap),
        ("Heading 1", layout.heading_size, 6 if layout is STANDARD else layout.heading_bottom),
        ("Title", layout.title_size, layout.title_gap),
    ]:
        settings = document.styles[style]
        settings.font.name = "Calibri"
        settings.font.size = Pt(size)
        settings.font.color.rgb = RGBColor.from_string("152C5B" if style in {"Title", "Heading 1"} else "202936")
        settings.paragraph_format.space_after = Pt(space)
        if layout is COMPACT:
            settings.paragraph_format.space_before = Pt(layout.heading_top if style == "Heading 1" else 0)
            settings.paragraph_format.line_spacing = Pt(11) if style in {"Normal", "List Bullet"} else 1.0
        if style in {"Title", "Heading 1"}:
            settings.paragraph_format.keep_with_next = True
    for kind, text in lines:
        document.add_paragraph(text, style=STYLES[kind])
    output = BytesIO()
    document.save(output)
    return output.getvalue()


def resume_pdf(sections, prefer_one_page=False):
    markup = pdf_markup(document_lines(sections))
    layout = export_layout(markup, prefer_one_page)
    media, content = page_box(layout)
    story = pdf_story(markup, layout)
    output = BytesIO()
    with pymupdf.DocumentWriter(output, "compress") as writer:
        story.write(writer, lambda *_: (media, content, None))
    return output.getvalue()
