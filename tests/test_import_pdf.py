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


def test_busy_ocr_returns_retryable_error_without_opening_workspace(browser, monkeypatch):
    class BusyReader:
        def acquire(self, timeout):
            return False

    monkeypatch.setattr("parsing.ocr_lock", BusyReader())
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_image(page.rect, stream=image_of("Experience\nBuilt billing APIs with Python."))
        response = browser.post("/resumes", files={"file": ("scan.pdf", pdf.tobytes())})
    assert response.status_code == 503
    assert "The scan reader is busy" in response.text and "location" not in response.headers
