from concurrent.futures import ThreadPoolExecutor
from difflib import SequenceMatcher
from io import BytesIO
from itertools import pairwise
from functools import lru_cache
from pathlib import Path
import re
from threading import BoundedSemaphore
from zipfile import BadZipFile, ZipFile

from docx import Document
from docx.opc.exceptions import PackageNotFoundError
from docx.table import Table
from lxml.etree import XMLSyntaxError
import pymupdf

from resume_structure import (BULLET, CAMEL_BOUNDARY, DATE_LINE, EMPLOYER, ROLE, contact_label, date_details,
                              header_fields, section_kind)

MAX_UPLOAD = 4 * 1024 * 1024
MAX_TEXT = 30_000
LATIN_PDF_LIGATURES = str.maketrans({"ﬀ": "ff", "ﬁ": "fi", "ﬂ": "fl", "ﬃ": "ffi", "ﬄ": "ffl"})
pdf_worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="resume-pdf")
pdf_slots = BoundedSemaphore(2)


class ResumeImportError(ValueError):
    pass


class ScanUnavailable(ResumeImportError):
    pass


@lru_cache(maxsize=1)
def ocr_model():
    from rapidocr_onnxruntime import RapidOCR
    weights = Path(__file__).with_name("models") / "en_PP-OCRv5_rec_mobile.onnx"
    return RapidOCR(rec_model_path=str(weights), intra_op_num_threads=2, inter_op_num_threads=1)


def page_bands(blocks, width):
    # A page may switch from a contact grid to prose to columns of skills.
    if any(block[0] >= width * .36 and section_kind(block[4].strip()) for block in blocks):
        return [(None, None, blocks)]
    headings = [block for block in blocks if section_kind(block[4].strip())]
    if not headings:
        return [(None, None, blocks)]
    bands = []
    body = []
    heading = None
    for block in sorted(blocks, key=lambda block: (block[1], block[0])):
        if block in headings:
            bands.append((section_kind(heading[4].strip()) if heading else None, heading, body))
            heading, body = block, []
        else:
            body.append(block)
    return [*bands, (section_kind(heading[4].strip()), heading, body)]


def dated_blocks(blocks, width):
    side = [block for block in blocks if block[2] < width * .28
            and DATE_LINE.fullmatch(block[4].splitlines()[0].strip())]
    if not side:
        return None
    right = {}
    for date in side:
        candidates = [block for block in blocks if block[0] > date[2] + 8 and abs(block[1] - date[1]) <= 5]
        if candidates:
            right[min(candidates, key=lambda block: block[0])] = date
    if not right:
        return None
    result = []
    for block in blocks:
        if block in right.values():
            continue
        lines = block[4].strip().splitlines()
        if block in right:
            dates, *location = right[block][4].strip().splitlines()
            split = min(2, len(lines))
            if split == 2 and lines[1].count("(") > lines[1].count(")"):
                end = next((i for i in range(2, len(lines)) if ")" in lines[i] and not BULLET.match(lines[i])), None)
                if end is not None and not any(BULLET.match(line) for line in lines[2:end]):
                    lines[1:end + 1] = [" ".join(lines[1:end + 1])]
            lines[split:split] = ["\t".join([dates, *location])]
        result.append(join_bullet_wraps(lines))
    return result


def starts_resume_row(line):
    return bool(section_kind(line) or date_details(line) or ("|" in line and header_fields(line, ROLE, EMPLOYER)))


def join_bullet_wraps(lines):
    rows = []
    for line in lines:
        if rows and BULLET.match(rows[-1]) and not BULLET.match(line) and not starts_resume_row(line.strip()):
            rows[-1] += " " + line.strip()
        else:
            rows.append(line)
    return "\n".join(rows)


SKILL_LABELS = {
    "languages", "programming languages", "frontend", "front end", "backend", "back end",
    "databases", "cloud", "cloud & devops", "devops", "testing", "testing & tools", "tools",
    "frameworks", "platforms", "libraries", "infrastructure",
}


def skill_table(blocks):
    baselines = {}
    for block in blocks:
        for line in block["lines"]:
            spans = line["spans"]
            if spans:
                baselines.setdefault(round(spans[0]["origin"][1]), []).append(spans)
    if len(baselines) < 2:
        return ""
    rows, columns = [], []
    for _, lines in sorted(baselines.items()):
        lines.sort(key=lambda line: line[0]["origin"][0])
        spans = [span for line in lines for span in line]
        ink = [(index, span) for index, span in enumerate(spans) if span["text"].strip()]
        for (_, left), (split, right) in pairwise(ink):
            bold_label = bool(left["flags"] & pymupdf.TEXT_FONT_BOLD and not right["flags"] & pymupdf.TEXT_FONT_BOLD)
            separated = right["origin"][0] - left["bbox"][2] >= 5
            if not (bold_label or separated):
                continue
            prefix = "".join(span["text"] for span in spans[:split]).strip()
            label = prefix.rstrip(":")
            if not (bold_label or prefix.endswith(":") or label.casefold() in SKILL_LABELS):
                continue
            if len(label) > 35 or BULLET.match(label):
                return ""
            value = "".join(span["text"] for span in spans[split:]).strip()
            rows.append(f"{label}: {value}")
            columns.append(right["origin"][0])
            break
        else:
            text = ["".join(span["text"] for span in line).strip() for line in lines]
            if columns and len(lines) == 1 and abs(spans[0]["origin"][0] - columns[-1]) <= 8:
                rows[-1] += " " + text[0]
            else:
                rows.extend(text)
    return "\n".join(rows) if len(columns) > 1 and max(columns) - min(columns) <= 8 else ""


def skill_rows(page, blocks):
    midpoint = page.rect.width / 2
    numbers = {block[5] for block in blocks}
    spanning = {block[5] for block in blocks if block[0] < midpoint < block[2]}
    if not numbers:
        return blocks
    flags = pymupdf.TEXTFLAGS_DICT & ~pymupdf.TEXT_PRESERVE_IMAGES
    body = [block for block in page.get_text("dict", flags=flags)["blocks"] if block["number"] in numbers]
    if table := skill_table(body):
        return [(*blocks[0][:4], table)]
    split = {}
    for block in body:
        number = block["number"]
        if table := skill_table([block]):
            split[number] = [(*block["bbox"], table)]
            continue
        if number not in spanning:
            continue
        rows = [(*line["bbox"], "".join(span["text"] for span in line["spans"])) for line in block["lines"]]
        if (any(row[2] <= midpoint for row in rows)
                and any(row[0] >= midpoint for row in rows)
                and not any(row[0] < midpoint < row[2] for row in rows)):
            split[block["number"]] = rows
    return [row for block in blocks for row in split.get(block[5], [block])]


def resume_header_order(blocks, width):
    if not blocks:
        return blocks
    first = blocks[0]
    if first[0] >= width / 2 and any(contact_label(line.strip()) in {"Email", "Phone"} for line in first[4].splitlines()):
        identity = [block for block in blocks[1:] if block[0] < width / 3 and block[1] < first[3]
                    and contact_label(block[4].splitlines()[0].strip()) == "Details"]
        if identity:
            return [*identity, *(block for block in blocks if block not in identity)]
    return column_order(blocks, width)


def native_text(page, blocks):
    bands = page_bands(blocks, page.rect.width)
    if len(bands) == 1:
        ordered = column_order(blocks, page.rect.width)
        return (page.get_text(sort=True).strip() if ordered is blocks else
                "\n".join(block[4].strip() for block in ordered))

    parts = []
    for kind, heading, body in bands:
        if heading:
            parts.append(heading[4].strip())
        dated = dated_blocks(body, page.rect.width) if kind in {"experience", "education"} else None
        if dated is not None:
            parts.extend(dated)
        elif kind == "experience" or kind is None:
            ordered = resume_header_order(body, page.rect.width) if kind is None else column_order(body, page.rect.width)
            parts.extend(join_bullet_wraps(block[4].strip().splitlines())
                         for block in ordered)
        elif kind == "projects":
            parts.append("\n\n".join(block[4].strip() for block in body))
        else:
            rows = skill_rows(page, body) if kind == "skills" else body
            parts.extend(block[4].strip() for block in column_order(rows, page.rect.width))
    return "\n".join(parts)


def column_order(blocks, width):
    # Sidebar headings identify gutters that are offset from the page midpoint.
    headings = [block for block in blocks if block[0] >= width * .36
                and section_kind(block[4].strip())]
    gutters = sorted({block[0] - 9 for block in headings}, reverse=True)
    for gutter in [*gutters, width / 2]:
        left = [block for block in blocks if block[2] <= gutter + 3]
        right = [block for block in blocks if block[0] >= gutter and block not in left]
        if not left or not right:
            continue
        top = max(min(block[1] for block in left), min(block[1] for block in right))
        bottom = min(max(block[3] for block in left), max(block[3] for block in right))
        right_lines = "\n".join(block[4] for block in right).splitlines()
        if bottom <= top or sum(any(ch.isalpha() for ch in line) for line in right_lines) < 2:
            continue
        spans = [block for block in blocks if block not in left and block not in right]
        pending = left + right
        ordered = []
        for span in spans:
            ordered.extend(block for block in pending if block[1] < span[1])
            pending = [block for block in pending if block[1] >= span[1]]
            ordered.append(span)
        return ordered + pending
    return blocks


def scanned_rows(page):
    try:
        from cv2 import error as ImageReadError
        from onnxruntime.capi.onnxruntime_pybind11_state import Fail, InvalidArgument, RuntimeException
    except (ImportError, OSError) as error:
        raise ScanUnavailable("The scan reader is unavailable. Retry or upload a text-based PDF or DOCX.") from error

    scale = min(2.0, 1650 / max(page.rect.width, page.rect.height))
    try:
        model = ocr_model()
        best = []
        best_score = (0, 0.0)
        angles = dict.fromkeys((0, (-page.rotation) % 360, 90, 270, 180))
        for angle in angles:
            matrix = pymupdf.Matrix(scale, scale).prerotate(angle)
            pixmap = page.get_pixmap(matrix=matrix, alpha=False)
            lines, _ = model(pixmap.tobytes("png"), use_cls=False)
            rows = []
            visible_text = 0.0
            for points, text, confidence in lines or []:
                if confidence < .65 or not any(char.isalnum() for char in text):
                    continue
                xs, ys = zip(*points)
                rows.append((min(xs), min(ys), max(xs), max(ys), text.strip()))
                if max(xs) - min(xs) >= max(ys) - min(ys):
                    visible_text += len(text) * confidence
            headings = sum(section_kind(row[4]) is not None for row in rows)
            score = headings, visible_text
            if rows and (not best or score > best_score):
                best_score = score
                offset = (pixmap.x, pixmap.y, pixmap.x, pixmap.y)
                best = [(*((pymupdf.Rect(row[:4]) + offset) * ~matrix), row[4])
                        for row in column_order(rows, pixmap.width)]
            if headings and visible_text >= 24:
                break
        return best
    except (RuntimeError, OSError, ImportError, ValueError, ImageReadError, Fail, InvalidArgument, RuntimeException) as error:
        raise ScanUnavailable("The scan reader could not finish. Retry or upload a text-based PDF or DOCX.") from error


def text_key(text):
    return "".join(char for char in text.casefold() if char.isalnum())


def is_ocr_duplicate(row, native_lines):
    box = pymupdf.Rect(row[:4])
    key = text_key(row[4])
    for native_box, native_key in native_lines:
        if not key or (box & native_box).get_area() <= box.get_area() * .4:
            continue
        if key == native_key or (len(key) >= 5 and key in native_key):
            return True
        if min(len(key), len(native_key)) >= 8 and SequenceMatcher(None, key, native_key).ratio() >= .9:
            return True
    return False


def unwrap_pdf_lines(text, blocks):
    contact_fields = {"Email", "Phone", "LinkedIn", "GitHub", "Website"}
    for block in blocks:
        for previous, current in pairwise(block[4].splitlines()):
            current = current.strip()
            previous = previous.rstrip()
            if (previous and current and current[0].islower() and not previous.endswith((".", "!", "?"))
                    and contact_label(previous) not in contact_fields and contact_label(current) not in contact_fields):
                text = text.replace(f"{previous}\n{current}", f"{previous} {current}", 1)
    return text


def extract_page(page):
    blocks = [block for block in page.get_text("blocks", sort=True) if block[6] == 0 and block[4].strip()]
    native = column_order(blocks, page.rect.width)
    text = native_text(page, blocks).replace("\u2060", "")
    text = unwrap_pdf_lines(text, native)
    images = {image["bbox"] for image in page.get_image_info()}
    image_area = sum((pymupdf.Rect(box) * page.rotation_matrix & page.rect).get_area() for box in images)
    sparse = sum(char.isalnum() for char in text) < 60
    outlined = sparse and any(kind in {"fill-path", "stroke-path"} for kind, *_ in page.get_bboxlog())
    if image_area < page.rect.get_area() * .10 and not outlined and not (sparse and images):
        return text, None

    scanned = scanned_rows(page)
    if not text:
        return "\n".join(row[4] for row in scanned), "ocr_pages" if scanned else None

    native_lines = []
    if scanned:
        flags = pymupdf.TEXTFLAGS_DICT & ~pymupdf.TEXT_PRESERVE_IMAGES
        for block in page.get_text("dict", flags=flags)["blocks"]:
            for line in block.get("lines", ()):
                key = text_key("".join(span["text"] for span in line["spans"]))
                if key:
                    native_lines.append((pymupdf.Rect(line["bbox"]) * page.rotation_matrix, key))
    additions = [row for row in scanned if not is_ocr_duplicate(row, native_lines)]
    if not additions:
        review_images = image_area >= page.rect.get_area() * .35 and len(text.split()) < 60
        return text, "image_review_pages" if review_images else None
    digital = [(*(pymupdf.Rect(block[:4]) * page.rotation_matrix), block[4]) for block in native]
    merged = sorted(digital + additions, key=lambda block: (round(block[1] / 8), block[0]))
    return "\n".join(block[4].strip() for block in column_order(merged, page.rect.width)), "ocr_pages"


def repeated_page_header(text, first_header):
    rows = text.splitlines()
    populated = [(index, line.strip()) for index, line in enumerate(rows) if line.strip()]
    if len(populated) >= 3:
        index, heading = populated[2]
        if [line for _, line in populated[:2]] == first_header and section_kind(heading):
            return "\n".join(rows[index:])
    return text


def pdf_text(data, details):
    try:
        with pymupdf.open(stream=data, filetype="pdf") as document:
            if not document.is_pdf:
                raise ResumeImportError("Choose a PDF file exported by your editor.")
            if document.needs_pass:
                raise ResumeImportError("This PDF is locked. Upload an unlocked copy.")
            if not 1 <= len(document) <= 20:
                raise ResumeImportError("Upload a PDF with 1 to 20 pages.")
            details["page_count"] = len(document)
            pages = []
            first_header = []
            length = 0
            for number, page in enumerate(document, start=1):
                text, notice = extract_page(page)
                if not text:
                    if not page.get_bboxlog():
                        details["unreadable_pages"].append(number)
                        continue
                    raise ResumeImportError(f"No readable text on page {number}. Upload a text-based PDF or a DOCX.")
                if notice:
                    details[notice].append(number)
                if not pages:
                    first_header = [line.strip() for line in text.splitlines() if line.strip()][:2]
                else:
                    text = repeated_page_header(text, first_header)
                text = re.sub(rf"\n[ \t]*{number} *[/] *{len(document)}[ \t]*$", "", text)
                length += len(text) + bool(pages)
                if length > MAX_TEXT:
                    raise ResumeImportError("The document must contain readable text under 30,000 characters.")
                pages.append(text)
            if not pages:
                where = "page 1" if len(document) == 1 else f"any of the {len(document)} pages"
                raise ResumeImportError(f"No readable text on {where}. Upload a PDF or DOCX with resume content.")
            return "\n".join(pages)
    except (RuntimeError, pymupdf.FileDataError, pymupdf.EmptyFileError) as error:
        raise ResumeImportError("This PDF could not be read. Try exporting a fresh copy.") from error


def run_pdf_job(operation, *args):
    # PyMuPDF calls stay on one thread. Accept one active job and one waiting job.
    if not pdf_slots.acquire(blocking=False):
        raise ScanUnavailable("The PDF reader is busy. Wait a moment and try again.")
    try:
        return pdf_worker.submit(operation, *args).result()
    finally:
        pdf_slots.release()


def read_pdf(data, details):
    return run_pdf_job(pdf_text, data, details)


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
            if not text and block._p.xpath(".//w:br[@w:type='page']"):
                yield "\f"
            if not text:
                continue
            properties = block._p.pPr
            numbering = properties.numPr if properties is not None else None
            if numbering is not None and numbering.numId is not None:
                is_list = numbering.numId.val > 0
            else:
                is_list = block.style.style_id.startswith(("ListBullet", "ListNumber"))
            yield f"• {text}" if is_list and not BULLET.match(text) else text


def include_docx_letterhead(document, first_page):
    if not document.sections:
        return first_page
    section = document.sections[0]
    header = section.first_page_header if section.different_first_page_header_footer else section.header
    if header.is_linked_to_previous:
        return first_page
    letterhead = list(word_lines(header))
    contact_types = {"Email", "Phone", "Website", "LinkedIn", "GitHub"}
    if not any(contact_label(line) in contact_types for line in letterhead):
        return first_page

    lines = first_page.splitlines()
    start = next((i for i, line in enumerate(lines) if section_kind(line)), min(1, len(lines)))
    identity = lines[:start]
    if contact_label(letterhead[0]) in contact_types:
        details = [*identity, *(line for line in letterhead if line not in identity)]
    else:
        details = [*letterhead, *(line for line in identity if line not in letterhead)]
    return "\n".join([*details, *lines[start:]])


def docx_text(data):
    try:
        with ZipFile(BytesIO(data)) as archive:
            if "word/document.xml" not in archive.namelist():
                raise ResumeImportError("This file is not a supported DOCX.")
            if sum(file.file_size for file in archive.infolist()) > 24 * 1024 * 1024:
                raise ResumeImportError("This DOCX is too large when opened.")
        document = Document(BytesIO(data))
        first, *later = "\n".join(word_lines(document)).split("\f")
        header = [line.strip() for line in first.splitlines() if line.strip()][:2]
        first = include_docx_letterhead(document, first)
        return "\n".join([first, *(repeated_page_header(page, header) for page in later)])
    except ResumeImportError:
        raise
    except (BadZipFile, PackageNotFoundError, XMLSyntaxError, KeyError, RuntimeError, ValueError) as error:
        raise ResumeImportError("This DOCX could not be read. Try exporting a fresh copy.") from error


def parse_resume(filename, data, *, details=None):
    if not data or len(data) > MAX_UPLOAD:
        raise ResumeImportError("Upload a non-empty file no larger than 4 MB.")
    extension = Path(filename).suffix.lower()
    if extension == ".pdf":
        if details is None:
            details = {}
        details.update(ocr_pages=[], unreadable_pages=[], image_review_pages=[])
        text = read_pdf(data, details).translate(LATIN_PDF_LIGATURES)
    elif extension == ".docx":
        text = docx_text(data)
    else:
        raise ResumeImportError("Choose a PDF or DOCX file.")
    if not text.strip():
        raise ResumeImportError("No readable text found. If this is a scan, export it as a PDF and upload it again.")
    if len(text) > MAX_TEXT:
        raise ResumeImportError("The document must contain readable text under 30,000 characters.")

    sections = []
    title = "Resume details"
    lines = []
    bullet_indent = None
    for raw in text.splitlines():
        line = raw.strip()
        indent = len(raw) - len(raw.lstrip())
        if section_kind(line):
            if lines:
                sections.append({"title": title, "text": "\n".join(lines)})
            title = CAMEL_BOUNDARY.sub(" ", line.rstrip(":")).strip()
            lines = []
            bullet_indent = None
        elif BULLET.match(line):
            lines.append(line)
            bullet_indent = indent
        elif (extension == ".pdf" and line and bullet_indent is not None
              and (indent > bullet_indent or (line[0].islower() and not lines[-1].endswith((".", "!", "?"))))
              and not starts_resume_row(line)):
            lines[-1] += " " + line
        elif line:
            lines.append(line)
            bullet_indent = None
        else:
            if lines and lines[-1] and section_kind(title) == "projects":
                lines.append("")
            bullet_indent = None
    if lines:
        sections.append({"title": title, "text": "\n".join(lines)})
    if not sections:
        raise ResumeImportError("The document has headings but no readable resume content.")
    return sections
