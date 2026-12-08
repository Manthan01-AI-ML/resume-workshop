from io import BytesIO
from functools import lru_cache
from pathlib import Path
import re
from threading import Lock
from zipfile import BadZipFile, ZipFile

from docx import Document
from docx.opc.exceptions import PackageNotFoundError
from docx.table import Table
from lxml.etree import XMLSyntaxError
import pymupdf

MAX_UPLOAD = 4 * 1024 * 1024
MAX_TEXT = 30_000
BULLET = re.compile(r"^\s*(?:[•●▪◦‣*–—-]|\d{1,3}[.)])\s+")
ocr_lock = Lock()
HEADINGS = {
    "summary", "profile", "objective", "professional summary", "experience",
    "work experience", "professional experience", "employment history",
    "education", "skills", "technical skills", "projects", "certifications",
    "awards", "publications", "languages", "volunteering",
}


class ResumeImportError(ValueError):
    pass


@lru_cache(maxsize=1)
def ocr_model():
    from rapidocr_onnxruntime import RapidOCR
    return RapidOCR(intra_op_num_threads=2, inter_op_num_threads=1)


def readable_page(page):
    blocks = [block for block in page.get_text("blocks", sort=True) if block[6] == 0 and block[4].strip()]
    midpoint = page.rect.width / 2
    left = [block for block in blocks if block[2] <= midpoint + 8]
    right = [block for block in blocks if block[0] >= midpoint - 8 and block not in left]
    if left and right:
        top = max(min(block[1] for block in left), min(block[1] for block in right))
        bottom = min(max(block[3] for block in left), max(block[3] for block in right))
        right_lines = "\n".join(block[4] for block in right).splitlines()
        if bottom > top and sum(any(ch.isalpha() for ch in line) for line in right_lines) >= 2:
            spans = [block for block in blocks if block not in left and block not in right]
            pending = left + right
            ordered = []
            for span in spans:
                ordered.extend(block for block in pending if block[1] < span[1])
                pending = [block for block in pending if block[1] >= span[1]]
                ordered.append(span)
            return "\n".join(block[4].strip() for block in ordered + pending)
    return page.get_text(sort=True).strip()


def scanned_text(page):
    images = page.get_image_info()
    if not any(abs(pymupdf.Rect(image["bbox"])) >= abs(page.rect) * .4 for image in images):
        return ""
    scale = min(2.0, 1650 / max(page.rect.width, page.rect.height))
    image = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=False).tobytes("png")
    with ocr_lock:
        lines, _ = ocr_model()(image)
    return "\n".join(text for _, text, confidence in (lines or []) if confidence >= .65).strip()


def pdf_text(data):
    try:
        with pymupdf.open(stream=data, filetype="pdf") as document:
            if not document.is_pdf:
                raise ResumeImportError("Choose a PDF file exported by your editor.")
            if document.needs_pass:
                raise ResumeImportError("This PDF is locked. Upload an unlocked copy.")
            if not 1 <= len(document) <= 20:
                raise ResumeImportError("Upload a PDF with 1 to 20 pages.")
            pages = []
            for number, page in enumerate(document, start=1):
                text = readable_page(page)
                if len(text.splitlines()) <= 3 or sum(char.isalnum() for char in text) < 60:
                    scanned = scanned_text(page)
                    if len(scanned.split()) > len(text.split()):
                        text = scanned
                if not text:
                    raise ResumeImportError(f"No readable text on page {number}. Upload a text-based PDF or a DOCX.")
                pages.append(text)
            return "\n".join(pages)
    except (RuntimeError, pymupdf.FileDataError, pymupdf.EmptyFileError) as error:
        raise ResumeImportError("This PDF could not be read. Try exporting a fresh copy.") from error


def word_lines(container):
    for block in container.iter_inner_content():
        if isinstance(block, Table):
            seen = set()
            for row in block.rows:
                for cell in row.cells:
                    if cell._tc not in seen:
                        seen.add(cell._tc)
                        yield from word_lines(cell)
        else:
            text = block.text.strip()
            if not text:
                continue
            properties = block._p.pPr
            numbering = properties.numPr if properties is not None else None
            if numbering is not None and numbering.numId is not None:
                is_list = numbering.numId.val > 0
            else:
                is_list = block.style.style_id.startswith(("ListBullet", "ListNumber"))
            yield f"• {text}" if is_list and not BULLET.match(text) else text


def docx_text(data):
    try:
        with ZipFile(BytesIO(data)) as archive:
            if "word/document.xml" not in archive.namelist():
                raise ResumeImportError("This file is not a supported DOCX.")
            if sum(file.file_size for file in archive.infolist()) > 24 * 1024 * 1024:
                raise ResumeImportError("This DOCX is too large when opened.")
        return "\n".join(word_lines(Document(BytesIO(data))))
    except ResumeImportError:
        raise
    except (BadZipFile, PackageNotFoundError, XMLSyntaxError, KeyError, RuntimeError, ValueError) as error:
        raise ResumeImportError("This DOCX could not be read. Try exporting a fresh copy.") from error


def parse_resume(filename, data):
    if not data or len(data) > MAX_UPLOAD:
        raise ResumeImportError("Upload a non-empty file no larger than 4 MB.")
    extension = Path(filename).suffix.lower()
    if extension == ".pdf":
        text = pdf_text(data)
    elif extension == ".docx":
        text = docx_text(data)
    else:
        raise ResumeImportError("Choose a PDF or DOCX file.")
    if not text.strip() or len(text) > MAX_TEXT:
        raise ResumeImportError("The document must contain readable text under 30,000 characters.")

    sections = []
    title = "Resume details"
    lines = []
    bullet_indent = None
    for raw in text.splitlines():
        line = raw.strip()
        indent = len(raw) - len(raw.lstrip())
        if line.casefold().rstrip(":").strip() in HEADINGS:
            if lines:
                sections.append({"title": title, "text": "\n".join(lines)})
            title = line.rstrip(":").strip()
            lines = []
            bullet_indent = None
        elif BULLET.match(line):
            lines.append(line)
            bullet_indent = indent
        elif extension == ".pdf" and line and bullet_indent is not None and indent > bullet_indent:
            # The PDF sorter indents wrapped lines more deeply than the bullet marker.
            lines[-1] += " " + line
        elif line:
            lines.append(line)
            bullet_indent = None
        else:
            bullet_indent = None
    if lines:
        sections.append({"title": title, "text": "\n".join(lines)})
    if not sections:
        raise ResumeImportError("The document has headings but no readable resume content.")
    return sections
