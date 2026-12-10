"""Render saved resume sections as an editable DOCX or a text PDF."""

from html import escape
from io import BytesIO
import re

from docx import Document
from docx.shared import Mm, Pt, RGBColor
import pymupdf

from parsing import BULLET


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


def resume_docx(sections):
    document = Document()
    page = document.sections[0]
    page.page_width, page.page_height = Mm(210), Mm(297)
    page.left_margin = page.right_margin = Mm(18)
    page.top_margin = page.bottom_margin = Mm(16)
    for style, size, space in [("Normal", 10.5, 4), ("List Bullet", 10.5, 4), ("Heading 1", 13, 6), ("Title", 22, 7)]:
        settings = document.styles[style]
        settings.font.name = "Calibri"
        settings.font.size = Pt(size)
        settings.font.color.rgb = RGBColor.from_string("152C5B" if style in {"Title", "Heading 1"} else "202936")
        settings.paragraph_format.space_after = Pt(space)
        if style in {"Title", "Heading 1"}:
            settings.paragraph_format.keep_with_next = True
    styles = {"title": "Title", "heading": "Heading 1", "bullet": "List Bullet", "text": "Normal"}
    for kind, text in document_lines(sections):
        document.add_paragraph(text, style=styles[kind])
    output = BytesIO()
    document.save(output)
    return output.getvalue()


def resume_pdf(sections):
    tags = {"title": ("h1", ""), "heading": ("h2", ""), "bullet": ("p", "• "), "text": ("p", "")}
    fragments = []
    for kind, text in document_lines(sections):
        tag, prefix = tags[kind]
        fragments.append(f'<{tag} class="{kind}">{prefix}{escape(text)}</{tag}>')
    css = """
        body { font-family: sans-serif; font-size: 10.5pt; color: #202936; }
        h1, h2 { color: #152c5b; page-break-after: avoid; }
        h1 { font-size: 22pt; margin: 0 0 7pt; }
        h2 { font-size: 13pt; margin: 11pt 0 5pt; }
        p { margin: 0 0 4pt; }
        .bullet { margin-left: 10pt; text-indent: -10pt; padding-left: 10pt; }
    """
    media = pymupdf.paper_rect("a4")
    content = media + (51, 45, -51, -45)
    story = pymupdf.Story("".join(fragments), user_css=css)
    output = BytesIO()
    with pymupdf.DocumentWriter(output, "compress") as writer:
        story.write(writer, lambda *_: (media, content, None))
    return output.getvalue()
