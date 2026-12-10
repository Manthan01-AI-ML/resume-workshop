from concurrent.futures import ThreadPoolExecutor
from threading import BoundedSemaphore, Event, get_ident

import pymupdf
import pytest

from parsing import ResumeImportError, parse_resume


def image_of(text, width=500, height=280):
    with pymupdf.open() as source:
        page = source.new_page(width=width, height=height)
        page.insert_text((25, 32), text, fontsize=17)
        return page.get_pixmap(matrix=pymupdf.Matrix(1.5, 1.5)).tobytes("png")


def test_digital_header_and_scanned_body_are_both_kept():
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_text((42, 55), "Avery Example\nPlatform Engineer\nPortfolio available on request\nBased in New Delhi", fontsize=15)
        image = image_of("Experience\nBuilt billing APIs with Python.\nSkills\nPostgreSQL and Docker", height=370)
        page.insert_image(pymupdf.Rect(35, 180, 560, 670), stream=image)
        payload = pdf.tobytes()

    extracted = parse_resume("hybrid.pdf", payload)
    assert "Avery Example" in extracted[0]["text"]
    assert any(item["title"] == "Experience" and "billing" in item["text"] and "Python" in item["text"]
               for item in extracted)
    assert any(item["title"] == "Skills" and "PostgreSQL" in item["text"] for item in extracted)


def test_tiled_scan_is_detected():
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_image(pymupdf.Rect(35, 25, 560, 290), stream=image_of("Experience\nBuilt billing APIs with Python."))
        page.insert_image(pymupdf.Rect(35, 292, 560, 557), stream=image_of("Skills\nPostgreSQL and Docker"))
        payload = pdf.tobytes()

    extracted = parse_resume("tiled.pdf", payload)
    assert [item["title"] for item in extracted] == ["Experience", "Skills"]


def test_mixed_sidebar_heading_is_not_hidden_by_a_wide_text_block(monkeypatch):
    monkeypatch.setattr("parsing.scanned_rows", lambda page: [
        (49, 76, 94, 86, "Experience"),
        (330, 110, 390, 123, "Skills"),
        (330, 216, 400, 229, "Tableau"),
    ])
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_text((45, 85), "Experience\nOwned the monthly reporting workstream across each operational division and tracked follow-through.\n"
                         "Built reports.\nReviewed metrics.\nEdited a task.\nClosed action items.", fontsize=10)
        page.insert_image(pymupdf.Rect(310, 104, 580, 320), stream=image_of("Skills\nTableau"), keep_proportion=False)
        sections = parse_resume("mixed-sidebar.pdf", pdf.tobytes())

    assert [section["title"] for section in sections] == ["Experience", "Skills"]
    assert "Tableau" not in sections[0]["text"]
    assert sections[1]["text"] == "Tableau"


def test_all_pdf_imports_run_on_one_worker_thread(monkeypatch):
    first_entered = Event()
    second_entered = Event()
    release_first = Event()
    caller_threads = set()
    parser_threads = set()

    def read_pdf(data, details):
        parser_threads.add(get_ident())
        if data == b"first":
            first_entered.set()
            assert release_first.wait(5)
        else:
            second_entered.set()
        return "Experience\nBuilt a reporting tool."

    def import_pdf(data):
        caller_threads.add(get_ident())
        return parse_resume("resume.pdf", data)

    monkeypatch.setattr("parsing.pdf_text", read_pdf)
    with ThreadPoolExecutor(max_workers=2) as callers:
        first = callers.submit(import_pdf, b"first")
        try:
            assert first_entered.wait(5)
            second = callers.submit(import_pdf, b"second")
            assert not second_entered.wait(.2)
        finally:
            release_first.set()
        assert first.result(timeout=5) == second.result(timeout=5)

    assert len(caller_threads) == 2
    assert len(parser_threads) == 1 and parser_threads.isdisjoint(caller_threads)


@pytest.mark.parametrize("rotation", [90, 180, 270])
def test_rotated_scan_preserves_reading_order(rotation):
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_image(page.rect, stream=image_of("Experience\nBuilt billing tools with Python.\nSkills\nPostgreSQL and Docker"))
        page.set_rotation(rotation)
        payload = pdf.tobytes()
    extracted = parse_resume("rotated.pdf", payload)
    assert [item["title"] for item in extracted] == ["Experience", "Skills"]
    assert "Python" in extracted[0]["text"] and "PostgreSQL" in extracted[1]["text"]


def test_large_unreadable_image_with_digital_header_gets_a_review_notice(monkeypatch):
    monkeypatch.setattr("parsing.scanned_rows", lambda page: [])
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_text((40, 80), "Avery Example\nResume Portfolio")
        page.insert_image(pymupdf.Rect(20, 160, 550, 800), stream=image_of(""), keep_proportion=False)
        payload = pdf.tobytes()
    details = {}
    assert parse_resume("mixed.pdf", payload, details=details)
    assert details["image_review_pages"] == [1]


def test_all_blank_pdf_is_rejected():
    with pymupdf.open() as pdf:
        pdf.new_page()
        pdf.new_page()
        with pytest.raises(ResumeImportError, match="No readable text"):
            parse_resume("blank.pdf", pdf.tobytes())


def test_import_refuses_to_silently_drop_an_unreadable_nonblank_page(monkeypatch):
    monkeypatch.setattr("parsing.scanned_rows", lambda page: [])
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((40, 50), "Experience\nBuilt a reporting tool.")
        pdf.new_page().draw_rect(pymupdf.Rect(40, 50, 300, 550), fill=(0, 0, 0))
        with pytest.raises(ResumeImportError, match="page 2"):
            parse_resume("partial.pdf", pdf.tobytes())


def test_full_pdf_queue_returns_retryable_error_without_opening_workspace(browser, monkeypatch):
    slots = BoundedSemaphore(2)
    assert slots.acquire(blocking=False) and slots.acquire(blocking=False)
    monkeypatch.setattr("parsing.pdf_slots", slots, raising=False)
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_text((40, 50), "Experience\nBuilt billing APIs with Python.")
        payload = pdf.tobytes()
    response = browser.post("/resumes", files={"file": ("resume.pdf", payload)})
    assert response.status_code == 503
    assert "The PDF reader is busy" in response.text and "location" not in response.headers
    slots.release()
    assert browser.post("/resumes", files={"file": ("resume.pdf", payload)}).status_code == 303


def test_rejected_pdfs_do_not_consume_import_capacity(browser):
    for _ in range(3):
        reply = browser.post("/resumes", files={"file": ("broken.pdf", b"not a PDF")})
        assert reply.status_code == 422 and "location" not in reply.headers
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((40, 50), "Experience\nBuilt billing tools with Python.")
        payload = pdf.tobytes()
    assert browser.post("/resumes", files={"file": ("resume.pdf", payload)}).status_code == 303


def test_wide_left_column_keeps_duties_separate_from_sidebar():
    with pymupdf.open() as pdf:
        page = pdf.new_page(width=612, height=792)
        page.insert_text((50, 100), "Design Experience")
        page.insert_text((50, 122), "Product Designer")
        page.insert_text((65, 155), "Designed an accessible approval workflow for finance teams.")
        page.insert_text((65, 172), "Led usability sessions with partner teams.")
        page.insert_text((390, 100), "Design Skills")
        page.insert_text((390, 124), "Figma")
        page.insert_text((390, 170), "Usability testing")
        sections = parse_resume("wide-column.pdf", pdf.tobytes())

    assert [item["title"] for item in sections] == ["Design Experience", "Design Skills"]
    assert "approval workflow" in sections[0]["text"]
    assert sections[1]["text"].splitlines() == ["Figma", "Usability testing"]


def test_wrapped_skill_stays_a_single_phrase():
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_text((50, 60), "Collections Skills")
        page.insert_text((50, 80), "Loan administration, Rights\ndocumentation")
        sections = parse_resume("wrapped.pdf", pdf.tobytes())

    assert sections == [{"title": "Collections Skills", "text": "Loan administration, Rights documentation"}]
