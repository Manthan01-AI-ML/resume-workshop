from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from threading import BoundedSemaphore, Event, get_ident

import pymupdf
import pytest

from parsing import ResumeImportError, parse_resume
from resume_export import resume_pdf
from resume_structure import structure_section


def image_of(text, width=500, height=280):
    with pymupdf.open() as source:
        page = source.new_page(width=width, height=height)
        page.insert_text((25, 32), text, fontsize=17)
        return page.get_pixmap(matrix=pymupdf.Matrix(1.5, 1.5)).tobytes("png")


def test_pdf_export_keeps_contact_text_searchable_with_default_flags():
    output = resume_pdf([
        {"title": "Resume details", "text": "Aria Fiffin\nfiffin@example.org"},
        {"title": "Experience", "text": "- Improved the handoff process."},
    ])
    with pymupdf.open(stream=output, filetype="pdf") as doc:
        page = doc[0]
        assert page.search_for("fiffin@example.org")
        assert "Aria Fiffin" in page.get_text()
        assert "Improved the handoff process." in page.get_text()


def test_pdf_import_expands_latin_ligatures_in_existing_text():
    page = pymupdf.paper_rect("a4")
    story = pymupdf.Story("<p>Aria Fiffin</p><p>fiffin@example.org</p><h2>Experience</h2><p>Improved the handoff process.</p>")
    output = BytesIO()
    with pymupdf.DocumentWriter(output, "compress") as writer:
        story.write(writer, lambda *_: (page, page + (36, 36, -36, -36), None))
    sections = parse_resume("existing.pdf", output.getvalue())
    assert [item["text"] for item in sections] == [
        "Aria Fiffin\nfiffin@example.org",
        "Improved the handoff process.",
    ]


def test_pdf_reads_identity_before_a_higher_right_hand_contact_block():
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_text((42, 65), "Avery Example\nDigital Marketing Manager | 4+ YEARS OF CAMPAIGN EXPERIENCE", fontsize=12, fontname="hebo")
        page.insert_text((420, 45), "+91 90000 00000\navery@example.com\nNew Delhi, India", fontsize=10)
        page.insert_text((42, 125), "PROFESSIONAL SUMMARY", fontsize=12, fontname="hebo")
        page.insert_text((42, 149), "Plans and measures digital campaigns.", fontsize=11)
        details, _ = parse_resume("contact.pdf", pdf.tobytes())

    assert details["text"].splitlines()[0] == "Avery Example"
    view = structure_section(details)
    assert view["identity"] == ["Avery Example", "Digital Marketing Manager | 4+ YEARS OF CAMPAIGN EXPERIENCE"]
    assert ("Phone", "+91 90000 00000") in view["contacts"]
    assert ("Email", "avery@example.com") in view["contacts"]


def test_pdf_keeps_role_headers_out_of_the_preceding_bullet():
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_text((40, 40), "Avery Example", fontsize=15)
        page.insert_text((40, 68), "WORK EXPERIENCE", fontsize=13, fontname="hebo")
        page.insert_text((40, 93), (
            "Northwind Studio | Digital Marketing Manager\n"
            "3 August 2026 - Present | India\n"
            "- Planned campaigns and reviewed\n"
            "  weekly results.\n"
            "Harbor Academy | Digital Marketer\n"
            "New Delhi | November 2024 - 27 July 2026\n"
            "- Managed paid search."
        ), fontsize=10)
        page.insert_text((40, 230), "KEY ACHIEVEMENTS", fontsize=13, fontname="hebo")
        page.insert_text((40, 253), "- Increased conversions by 12%.", fontsize=10)
        sections = parse_resume("roles.pdf", pdf.tobytes())

    assert [section["title"] for section in sections] == ["Resume details", "WORK EXPERIENCE", "KEY ACHIEVEMENTS"]
    entries = structure_section(sections[1])["entries"]
    assert [(role["title"], role["organization"], role["dates"], role.get("location"), role["lines"])
            for role in entries] == [
        ("Digital Marketing Manager", "Northwind Studio", "3 August 2026 - Present", "India",
         ["- Planned campaigns and reviewed weekly results."]),
        ("Digital Marketer", "Harbor Academy", "November 2024 - 27 July 2026", "New Delhi",
         ["- Managed paid search."]),
    ]


def test_pdf_skill_table_keeps_wrapped_values_under_their_column():
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_text((40, 40), "Avery Example", fontsize=15)
        page.insert_text((40, 68), "CORE SKILLS", fontsize=13, fontname="hebo")
        page.insert_text((40, 90), "Creative", fontsize=10, fontname="hebo")
        page.insert_text((140, 90), "Canva, Premiere Pro,", fontsize=10)
        page.insert_text((140, 103), "Photoshop (Basic)", fontsize=10)
        page.insert_text((40, 116), "Analytics", fontsize=10, fontname="hebo")
        page.insert_text((140, 116), "Google Analytics,", fontsize=10)
        page.insert_text((140, 129), "WordPress, Blogger", fontsize=10)
        _, skills = parse_resume("wrapped-skills.pdf", pdf.tobytes())

    assert structure_section(skills)["groups"] == [
        {"label": "Creative", "items": ["Canva", "Premiere Pro", "Photoshop (Basic)"]},
        {"label": "Analytics", "items": ["Google Analytics", "WordPress", "Blogger"]},
    ]


@pytest.mark.parametrize(("label_font", "row_gap", "next_section"), [
    ("hebo", 13, False),
    ("hebo", 21, False),
    ("helv", 13, False),
    ("hebo", 13, True),
])
def test_programming_language_row_stays_in_technical_skills(label_font, row_gap, next_section):
    skill_rows = [
        ("Languages", "TypeScript, Python, SQL"),
        ("Backend", "FastAPI, Node.js, REST APIs"),
        ("Databases", "PostgreSQL, Redis"),
        ("Frontend", "React, CSS"),
        ("Cloud & DevOps", "AWS, Docker"),
        ("Testing & Tools", "Jest, Playwright"),
    ]
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_text((40, 45), "Alex Sample", fontsize=15)
        page.insert_text((40, 70), "TECHNICAL SKILLS", fontsize=12, fontname="hebo")
        for position, (label, items) in enumerate(skill_rows):
            y = 90 + position * row_gap
            page.insert_text((40, y), label, fontsize=9, fontname=label_font)
            page.insert_text((114, y), items, fontsize=9)
        heading_y = 90 + (len(skill_rows) - 1) * row_gap + 43
        page.insert_text((40, heading_y), "LANGUAGES", fontsize=12, fontname="hebo")
        page.insert_text((40, heading_y + 15), "English (fluent), Hindi (native)", fontsize=10)
        if next_section:
            page.insert_text((40, heading_y + 40), "EXPERIENCE", fontsize=12, fontname="hebo")
            page.insert_text((40, heading_y + 55), "Developed inventory forms using FastAPI.", fontsize=10)
        sections = parse_resume("skills.pdf", pdf.tobytes())

    headings = ["Resume details", "TECHNICAL SKILLS", "LANGUAGES"]
    if next_section:
        headings.append("EXPERIENCE")
    assert [section["title"] for section in sections] == headings
    assert sections[1]["text"].splitlines() == [f"{label}: {items}" for label, items in skill_rows]
    assert sections[2]["text"] == "English (fluent), Hindi (native)"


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


def test_pdf_reads_layout_changes_within_a_page():
    with pymupdf.open() as pdf:
        page = pdf.new_page(width=600, height=800)
        lines = [
            (45, 40, "Alex Example  Data Analyst"),
            (60, 62, "alex@example.com"),
            (325, 62, "https://example.com/portfolio"),
            (60, 80, "Pune, Maharashtra"),
            (325, 80, "+91 1234567890"),
            (45, 110, "Career Summary"),
            (45, 131, "Data analyst who builds dashboards and supports teams across the business."),
            (45, 160, "Professional Experience"),
            (45, 182, "01/2024 - Present\nPune, India"),
            (165, 182, "Data Analyst\nExample Labs\n- Built a weekly report."),
            (45, 260, "Skills"),
            (45, 281, "Analytics"),
            (325, 281, "Delivery"),
            (55, 302, "- Python, SQL"),
            (335, 302, "- Docker, Git"),
            (45, 344, "Projects"),
            (45, 368, "Inventory Dashboard\nBuilt a weekly view of stock over time."),
            (45, 420, "Delivery Tracker\nDeveloped a queue for incoming work."),
        ]
        for x, y, text in lines:
            page.insert_text((x, y), text)
        sections = parse_resume("mixed-layout.pdf", pdf.tobytes())

    details, summary, experience, skills, projects = sections
    assert "https://example.com/portfolio" in details["text"]
    assert "+91 1234567890" in details["text"]
    assert summary["text"].startswith("Data analyst")
    view = structure_section(experience)
    assert [(entry["title"], entry["dates"], entry["location"]) for entry in view["entries"]] == [
        ("Data Analyst", "01/2024 - Present", "Pune, India"),
    ]
    assert structure_section(skills)["groups"] == [
        {"label": "Analytics", "items": ["Python", "SQL"]},
        {"label": "Delivery", "items": ["Docker", "Git"]},
    ]
    assert [project["title"] for project in structure_section(projects)["projects"]] == [
        "Inventory Dashboard", "Delivery Tracker",
    ]
