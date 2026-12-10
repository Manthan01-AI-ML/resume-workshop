import pytest

from agents import choose_section
from resume_structure import section_kind, structure_section


@pytest.mark.parametrize(("heading", "expected"), [
    ("Hospitality Experience", "experience"), ("Work History", "experience"),
    ("EarlierQualityExperience", "experience"), ("Academic Background", "education"),
    ("Education and Training", "education"), ("Design Skills", "skills"),
    ("Planning Tools", "skills"), ("QualitySystems", "skills"),
    ("ProfessionalSummary", "summary"), ("Professional Profile", "summary"),
    ("Selected Documentation", "projects"), ("Classroom Project", "projects"),
    ("BA in Early Childhood Education", None),
    ("coached people with limited work experience", None), ("Google Analytics", None),
])
def test_section_kind_recognizes_headings_without_matching_sentences(heading, expected):
    assert section_kind(heading) == expected


def test_work_roles_keep_employers_dates_and_responsibilities():
    text = (
        "Senior Engineer | Northwind | Jan 2021 – Present\n"
        "• Rolled out FastAPI in 2022.\n"
        "Continued responsibility on a wrapped line.\n"
        "Contoso Ltd\n"
        "Developer (Contract)\n"
        "2019 to 2020\n"
        "- Built deployment tools.\n"
        "Research Assistant at Fictional Lab\n"
        "- Wrote reports."
    )
    section = {"title": "Professional Experience", "text": text}
    display = structure_section(section)

    assert display["kind"] == "experience"
    assert [(entry["title"], entry["organization"], entry["dates"], entry["lines"])
            for entry in display["entries"]] == [
        ("Senior Engineer", "Northwind", "Jan 2021 – Present",
         ["• Rolled out FastAPI in 2022.", "Continued responsibility on a wrapped line."]),
        ("Developer (Contract)", "Contoso Ltd", "2019 to 2020", ["- Built deployment tools."]),
        ("Research Assistant", "Fictional Lab", "", ["- Wrote reports."]),
    ]
    assert section == {"title": "Professional Experience", "text": text}


def test_ambiguous_experience_is_readable_without_promoting_a_responsibility():
    text = "Built billing tools for 2020–2022 cohorts.\n• Led a team of four."
    display = structure_section({"title": "Employment History", "text": text})

    assert display["kind"] == "text"
    assert display["lines"] == text.splitlines()


@pytest.mark.parametrize("text", [
    "Software Engineer\nNorthwind\nMarch 2019 - December 2020\nDelivered releases",
    "Northwind\nSoftware Engineer\nMarch 2019 - December 2020\nDelivered releases",
    "Software Engineer – Northwind (March 2019 - December 2020)\nDelivered releases",
])
def test_a_standalone_date_range_anchors_adjacent_role_and_employer(text):
    display = structure_section({"title": "Experience", "text": text})

    assert display["entries"] == [{
        "title": "Software Engineer", "organization": "Northwind", "dates": "March 2019 - December 2020",
        "header": "", "lines": ["Delivered releases"],
    }]


def test_a_short_responsibility_mentioning_a_role_stays_in_the_body():
    text = "Engineer | Northwind\nPartnered with the product manager\nResearch Assistant"
    display = structure_section({"title": "Experience", "text": text})

    assert [(entry["title"], entry["lines"]) for entry in display["entries"]] == [
        ("Engineer", ["Partnered with the product manager"]), ("Research Assistant", []),
    ]


def test_adjacent_roles_do_not_use_a_job_title_as_an_employer():
    display = structure_section({"title": "Experience", "text": "Engineer\nDeveloper\n2021–2022\n• Built tools."})

    assert [(entry["title"], entry["organization"], entry["dates"]) for entry in display["entries"]] == [
        ("Engineer", "", ""), ("Developer", "", "2021–2022"),
    ]


def test_an_undated_role_keeps_an_explicit_employer_marker():
    display = structure_section({"title": "Community Experience", "text": (
        "Volunteer Outreach Assistant\nCobalt Seed Food Network\nCoordinated a weekly volunteer rota."
    )})

    assert display["entries"] == [{
        "title": "Volunteer Outreach Assistant", "organization": "Cobalt Seed Food Network", "dates": "",
        "header": "", "lines": ["Coordinated a weekly volunteer rota."],
    }]


@pytest.mark.parametrize(("role", "organization", "date"), [
    ("Supply Chain Planner", "Alder Carton Works", "02/2022 - Present"),
    ("Lead Preschool Educator", "Clover Ferry Learning Center", "Aug 2020 - Present"),
    ("Electrical Maintenance Apprentice", "North House Electrical", "May2017-Sep2020"),
    ("Hotel OperationsSupervisor", "WrenstoneHouse Hotel", "Oct 2020-Present"),
])
def test_niche_roles_allow_tab_separated_employer_and_dates(role, organization, date):
    display = structure_section({"title": "Field Experience", "text": f"{role}\n{organization}\t{date}\n• A duty."})

    assert display["entries"] == [{
        "title": role, "organization": organization, "dates": date, "header": "", "lines": ["• A duty."],
    }]


@pytest.mark.parametrize("qualification", ["BFA in Interaction Design", "BBA in Information Systems", "AAS in Construction Management"])
def test_common_qualification_abbreviations_start_an_education_entry(qualification):
    display = structure_section({"title": "Academic Background", "text": f"{qualification}\nSonoran Ridge College\n2017"})

    assert display["entries"] == [{
        "title": qualification, "organization": "Sonoran Ridge College", "dates": "2017", "header": "", "lines": [],
    }]


def test_ambiguous_header_keeps_original_wording_within_recognized_section():
    display = structure_section({"title": "Work Experience", "text": (
        "Emerald and Partners | Delivery Group | Sept 2014 – Dec 2016\n"
        "• Coordinated a pilot.\n"
        "Engineer | Northwind\n"
        "• Coached interns."
    )})

    assert display["kind"] == "experience"
    first, second = display["entries"]
    assert first["header"] == "Emerald and Partners | Delivery Group | Sept 2014 – Dec 2016"
    assert first["title"] == first["organization"] == first["dates"] == ""
    assert first["lines"] == ["• Coordinated a pilot."]
    assert second["title"] == "Engineer"


def test_education_preserves_qualification_institution_and_details():
    display = structure_section({"title": "Education", "text": (
        "State University | B.Sc. in Computer Science | 2019–2023\n"
        "GPA: 3.8/4.0\n"
        "Master of Science in Computing\n"
        "Example Institute\n"
        "2025\n"
        "Thesis: Accessible navigation"
    )})

    assert display["kind"] == "education"
    assert [(entry["title"], entry["organization"], entry["dates"], entry["lines"])
            for entry in display["entries"]] == [
        ("B.Sc. in Computer Science", "State University", "2019–2023", ["GPA: 3.8/4.0"]),
        ("Master of Science in Computing", "Example Institute", "2025", ["Thesis: Accessible navigation"]),
    ]


def test_skills_preserve_explicit_groups_and_delimiters_inside_names():
    display = structure_section({"title": "Technical Skills", "text": (
        "Languages: Python, C++, R\n"
        "Tools: Node.js · ASP.NET · AWS (EC2, S3)\n"
        "Git\n"
        "No experience with Kubernetes"
    )})

    assert display["kind"] == "skills"
    assert display["groups"] == [
        {"label": "Languages", "items": ["Python", "C++", "R"]},
        {"label": "Tools", "items": ["Node.js", "ASP.NET", "AWS (EC2, S3)"]},
    ]
    assert display["lines"] == ["Git", "No experience with Kubernetes"]


def test_unlabeled_skills_use_no_invented_category():
    display = structure_section({"title": "Skills", "text": "Git\nPython, SQLite • PostgreSQL"})

    assert display["kind"] == "skills"
    assert display["groups"] == [{"label": "", "items": ["Git", "Python", "SQLite", "PostgreSQL"]}]


def test_unrelated_sections_keep_paragraph_breaks_and_original_content():
    display = structure_section({"title": "Summary", "text": "I worked at Northwind.\n\nSecond paragraph."})

    assert display["kind"] == "summary"
    assert display["lines"] == ["I worked at Northwind.", "", "Second paragraph."]


@pytest.mark.parametrize(("message", "index"), [
    ("shorten my experience", 1), ("improve my skills", 2), ("summarize my summary", 0),
])
def test_chat_finds_same_section_as_the_reader(message, index):
    sections = [{"title": title} for title in ("Design Profile", "Work History", "Design Tools")]
    assert choose_section(message, sections) == index
