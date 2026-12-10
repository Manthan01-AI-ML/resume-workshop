import re

from fastapi.testclient import TestClient
from google.cloud import firestore
from google.cloud.firestore import Client
import pytest

from agents import ResumeCoach, match_jd
from app import create_app
from learning import suggest_courses


@pytest.fixture
def sample(browser):
    with TestClient(create_app(Client(project="demo-careerflow-test"), coach=ResumeCoach(embed=None)),
                    follow_redirects=False) as client:
        path = client.post("/resumes/sample").headers["location"]
        yield client, path


def check_match(client, path, jd=None):
    form = {"message": "Check job match"}
    if jd is not None:
        form["jd"] = jd
    response = client.post(path + "/chat", data=form)
    assert response.status_code == 303
    return client.get(response.headers["location"]).text


@pytest.mark.parametrize(("requirement", "course"), [
    ("Kubernetes", "Fundamentals of Kubernetes Deployment"),
    ("Proficiency in SQL", "SQL for Data Science"),
    ("GA4", "Introduction to Google Analytics (GA4)"),
    ("Search engine optimization", "Google SEO Fundamentals"),
    ("Microsoft Excel", "Excel Skills for Business"),
    ("Project management", "Foundations of Project Management"),
    ("Financial accounting", "Principles of Financial Accounting"),
    ("Figma", "Create High-Fidelity Designs and Prototypes in Figma"),
    ("Hands-on experience using Salesforce CRM", "Lead Management in Salesforce"),
    ("Working knowledge of HubSpot CRM", "Manage Leads with HubSpot"),
    ("Familiar with B2B prospecting", "Mastering Digital Prospecting Foundations"),
    ("Proficient in sales pipeline management", "Opportunity Management in Salesforce"),
    ("Contract negotiation", "Successful Negotiation"),
    ("Account management", "Account Management &amp; Sales Force Design"),
    ("Medical terminology", "Medical Terminology I"),
    ("Supply chain logistics", "Supply Chain Logistics"),
    ("Microsoft Power BI", "Visualization for Data Analysis with Power BI"),
    ("Customer support", "Customer Service Fundamentals"),
    ("Recruiting", "Recruiting, Hiring, and Onboarding Employees"),
    ("Understanding of UX research", "Conduct UX Research and Test Early Concepts"),
    ("Basic knowledge of online teaching", "Teaching Online: Design Engaging Digital Lessons"),
    ("Fundamentals of technical support", "Technical Support Fundamentals"),
    ("Cybersecurity fundamentals", "Foundations of Cybersecurity"),
    ("Tableau", "Fundamentals of Visualization with Tableau"),
    ("Foundational knowledge of bookkeeping", "Bookkeeping basics"),
])
def test_express_learning_uses_the_missing_skill(sample, requirement, course):
    client, path = sample
    page = check_match(client, path, f"Required Qualifications\n- Python\n- {requirement}")
    assert "Close skill gaps with Express learning" in page
    assert course in page and "https://www.coursera.org/learn/" in page
    assert "Practice task" in page
    assert 'data-projected-score="100"' in page
    assert 'data-current-score="50"' in page
    assert "Show evidence of the skills below" in page
    assert "50% JD evidence coverage" in page
    assert "Version 1" in page


@pytest.mark.parametrize("jd", [
    "Required Qualifications\n- Kubernetes or Python",
    "Required Qualifications\n- 3+ years of production Kubernetes experience",
    "Required Qualifications\n- Certified Kubernetes Administrator (CKA)",
    "Required Qualifications\n- Python\n\nPreferred Qualifications\n- Kubernetes",
    "Required Qualifications\n- Garden planning",
    "Required Qualifications\n- 3+ years of Salesforce CRM experience",
    "Required Qualifications\n- Salesforce Administrator certification",
    "Required Qualifications\n- Salesforce CRM and HubSpot CRM",
    "Required Qualifications\n- Python\n\nPreferred Qualifications\n- Salesforce CRM",
])
def test_express_learning_omits_non_trainable_or_unmatched_catalogue_rows(sample, jd):
    client, path = sample
    page = check_match(client, path, jd)
    assert "Close skill gaps with Express learning" not in page
    assert "www.coursera.org/learn/" not in page


def test_express_learning_switches_with_the_jd_and_survives_reload(sample):
    client, path = sample
    assert "Fundamentals of Kubernetes Deployment" in check_match(client, path)
    page = check_match(client, path, "Required Qualifications\n- GA4\n- SEO")
    assert "Introduction to Google Analytics (GA4)" in page
    assert "Google SEO Fundamentals" in page
    assert "Fundamentals of Kubernetes Deployment" not in page
    assert "Google SEO Fundamentals" in client.get(path).text
    assert "Close skill gaps with Express learning" not in check_match(client, path, "Python")


def test_express_learning_can_recommend_one_complete_skill_alternative(sample):
    client, path = sample
    page = check_match(client, path, "Required Qualifications\n- Python\n- SQL or Tableau")
    assert "SQL or Tableau" in page and "SQL for Data Science" in page
    assert 'data-current-score="50"' in page
    assert 'data-projected-score="100"' in page
    assert "Fundamentals of Visualization with Tableau" not in page
    assert "Close skill gaps with Express learning" not in check_match(client, path, "Required Qualifications\n- SQL and Tableau")


def test_applied_manual_corrections_refresh_coverage_and_courses(sample):
    client, path = sample
    assert "67%</strong> JD evidence coverage" in check_match(client, path)

    def apply_skills(version, text):
        preview = client.post(path + "/preview", data={"base": version, "section": 2, "text": text})
        assert preview.status_code == 303
        assert client.post(preview.headers["location"] + "/apply").status_code == 303
        return client.get(path).text

    assert "100%</strong> JD evidence coverage" in apply_skills(1, "Python\nFastAPI\nKubernetes")
    assert "Close skill gaps with Express learning" not in client.get(path).text
    assert "67%</strong> JD evidence coverage" in apply_skills(2, "Python\nFastAPI")
    assert "Fundamentals of Kubernetes Deployment" in check_match(client, path)


@pytest.mark.parametrize("later_turns", [0, 18])
def test_confirmed_fact_only_counts_in_the_versions_that_contain_it(sample, later_turns):
    client, path = sample
    assert "67%</strong> JD evidence coverage" in check_match(client, path)
    chat = path + "/chat"
    assert client.post(chat, data={"message": "Edit my first Experience bullet", "section": 1,
                                   "confirmed": "I built Kubernetes deployments."}).status_code == 303
    preview = re.search(r'href="([^"]+/proposals/[^"]+)">Review proposal', client.get(path).text)[1]
    assert "67%</strong> JD evidence coverage" in check_match(client, path)
    assert client.post(preview + "/apply").status_code == 303
    assert "100%</strong> JD evidence coverage" in client.get(path).text
    for _ in range(later_turns):
        assert client.post(chat, data={"message": "What did I do with FastAPI?"}).status_code == 303
    assert "100%</strong> JD evidence coverage" in check_match(client, path)
    correction = client.post(path + "/preview", data={"base": 2, "section": 1,
                                                       "text": "Supported a FastAPI rollout."})
    assert client.post(correction.headers["location"] + "/apply").status_code == 303
    page = client.get(path).text
    assert "67%</strong> JD evidence coverage" in page
    assert "Fundamentals of Kubernetes Deployment" in page


def test_rephrasing_does_not_create_new_match_evidence(sample):
    client, path = sample
    jd = "Required Qualifications\n- Built Python scripts\n- FastAPI"
    assert "50%</strong> JD evidence coverage" in check_match(client, path, jd)
    assert client.post(path + "/chat", data={"message": "Use stronger action verbs in my Experience."}).status_code == 303
    proposal = re.search(r'href="([^"]+/proposals/[^"]+)">Review proposal', client.get(path).text)
    assert proposal
    assert "Built Python scripts" in client.get(proposal[1]).text
    assert client.post(proposal[1] + "/apply").status_code == 303
    assert "50%</strong> JD evidence coverage" in check_match(client, path)


def test_older_saved_corrections_remain_match_evidence(sample):
    client, path = sample
    db = Client(project="demo-careerflow-test")
    resume = db.collection("resumes").document(path.rsplit("/", 1)[1])
    assert "67%</strong> JD evidence coverage" in check_match(client, path)
    old_match = resume.get().to_dict()["job_match"]
    old_match.pop("rubric", None)
    preview = client.post(path + "/preview", data={"base": 1, "section": 2,
                                                  "text": "Python\nFastAPI\nKubernetes"})
    assert client.post(preview.headers["location"] + "/apply").status_code == 303
    resume.collection("versions").document("2").update({"evidence": firestore.DELETE_FIELD})
    resume.update({"job_match": old_match})
    assert "100%</strong> JD evidence coverage" in client.get(path).text
    assert resume.get().to_dict()["job_match"]["score"] == 100


@pytest.mark.parametrize("posting", [
    "Developer\n- Python\n- FastAPI\n- Docker is preferred.",
    "Developer\n- Must have experience with\n  FastAPI.\n- Python\n- Docker is preferred.",
    "Developer\nAbout us\nWe build APIs.\nExperience with FastAPI is required.\n"
    "Python is required.\nPreferred Qualifications\nDocker",
])
def test_headings_optional_and_required_lines_can_mix(posting):
    rows, score = match_jd(posting, [{"text": "Python\nFastAPI"}], [], None)
    assert score == 100
    assert [row["status"] for row in rows] == ["Supported", "Supported", "Evidence missing"]
    assert rows[-1]["preferred"]


@pytest.mark.parametrize("title", ["Support Engineer", "Customer Success Manager"])
def test_title_above_explicit_requirements_is_not_scored(title):
    jd = f"{title}\nPython is required.\nKubernetes is required."
    rows, score = match_jd(jd, [{"text": "Python"}], [], None)
    assert score == 50
    assert [row["status"] for row in rows] == ["Supported", "Evidence missing"]
    assert [row["requirement"] for row in rows] == ["Python is required.", "Kubernetes is required."]


def test_role_title_above_a_plain_skill_list_is_not_scored():
    rows, score = match_jd("Associate Support Engineer\nPython\nKubernetes", [{"text": "Python"}], [], None)
    assert score == 50
    assert [row["requirement"] for row in rows] == ["Python", "Kubernetes"]


@pytest.mark.parametrize("jd", [
    "Support Engineer\nPython is required. Kubernetes is not required.",
    "Support Engineer\nPython is required.\nBenefits\n- Health insurance\n- Paid leave",
])
def test_optional_text_is_not_in_the_required_denominator(jd):
    rows, score = match_jd(jd, [{"text": "Python"}], [], None)
    assert score == 100
    assert [row["requirement"] for row in rows if not row["preferred"]] == ["Python is required."]


def test_reload_refreshes_a_match_from_the_old_rubric(sample):
    client, path = sample
    jd = "Support Engineer\nPython is required.\nKubernetes is required."
    assert "50%</strong> JD evidence coverage" in check_match(client, path, jd)
    resume = Client(project="demo-careerflow-test").collection("resumes").document(path.rsplit("/", 1)[1])
    old_match = resume.get().to_dict()["job_match"]
    old_match.pop("rubric")
    resume.update({"job_match": {**old_match, "score": 33}})
    assert "50%</strong> JD evidence coverage" in client.get(path).text
    assert resume.get().to_dict()["job_match"]["score"] == 50


@pytest.mark.parametrize(("skills", "coverage"), [
    ("Python", 50),
    ("HubSpot", 50),
    ("Python\nHubSpot", 100),
    ("Python\nSalesforce", 100),
    ("FastAPI", 0),
])
def test_score_requires_each_part_of_a_mixed_requirement(skills, coverage):
    rows, score = match_jd("Required Qualifications\n- Python and (Salesforce or HubSpot)",
                           [{"text": skills}], [], None)
    assert len(rows) == 1 and score == coverage


@pytest.mark.parametrize(("skills", "coverage", "proof"), [
    ("Python\nSQL", 100, "Python\nSQL"),
    ("Java\nGo", 100, "Java\nGo"),
    ("Python\nGo", 50, "Python"),
    ("Ruby", 0, ""),
])
def test_grouped_alternatives_keep_evidence_in_one_branch(skills, coverage, proof):
    jd = "(Python and SQL) or (Java and Go)"
    rows, score = match_jd(jd, [{"text": skills}], [], None)
    assert score == coverage and rows[0]["evidence"] == proof
    assert not suggest_courses(rows)


def test_nested_group_preserves_skill_prefixes_and_uses_the_complete_branch():
    jd = "FastAPI and ((experience with Python and SQL) or (experience with Java and Go))"
    rows, score = match_jd(jd, [{"text": "FastAPI\nPython\nJava\nGo"}], [], None)
    assert score == 100
    assert rows[0]["evidence"] == "FastAPI\nJava\nGo"


def test_either_can_introduce_complete_branches_without_parentheses():
    jd = "Either Python and SQL or Java and Go"
    assert match_jd(jd, [{"text": "Python\nSQL"}], [], None)[1] == 100
    assert match_jd(jd, [{"text": "Java\nGo"}], [], None)[1] == 100
    assert match_jd(jd, [{"text": "Python\nGo"}], [], None)[1] == 50


def test_confirmation_without_apply_preserves_current_suggestions(sample):
    client, path = sample
    assert "Fundamentals of Kubernetes Deployment" in check_match(client, path)
    response = client.post(path + "/chat", data={
        "message": "Tell me about my resume",
        "section": "1",
        "confirmed": "I built Kubernetes deployment checks.",
    })
    assert response.status_code == 303
    assert "Fundamentals of Kubernetes Deployment" in client.get(path).text
    after = check_match(client, path)
    assert "67% JD evidence coverage" in after
    assert "Close skill gaps with Express learning" in after


def test_projection_only_counts_gaps_with_recommendations(sample):
    client, path = sample
    page = check_match(client, path, "Required Qualifications\n- Python\n- SQL\n- Garden planning")
    assert "33% JD evidence coverage" in page
    assert 'data-projected-score="67"' in page
    assert "SQL for Data Science" in page


def test_course_can_address_a_partial_skill_match():
    rows, score = match_jd("Supply chain logistics", [{"text": "Supply Chain Planner"}], [],
                           lambda texts: [[1.0] for _ in texts])
    assert score == 50
    assert rows[0]["status"] == "Partial"
    [(requirement, course)] = suggest_courses(rows)
    assert requirement == "Supply chain logistics"
    assert course.slug == "supply-chain-logistics"


def test_match_opens_the_learning_results_automatically(sample):
    client, path = sample
    response = client.post(path + "/chat", data={"message": "Check job match"})
    assert response.headers["location"] == path + "#express-learning"
    result = client.get(path).text
    assert 'id="express-learning"' in result
    assert "20,000+" in result and "Enrollment reported by Coursera" in result


def test_course_card_shows_the_provider_action_and_available_enrollment(sample):
    client, path = sample
    page = check_match(client, path, "Required Qualifications\n- Customer support\n- GA4")
    assert page.count(">View course on Coursera</a>") == 2
    assert page.count('class="course-enrollment"') == 1
    assert "64,000+ learners enrolled" in page
    assert "Enrollment reported by Coursera" in page


def test_uncatalogued_required_gaps_are_expanded_on_the_match(sample):
    client, path = sample
    page = check_match(client, path, "Required Qualifications\n- Garden planning\n- Python")
    assert '<details class="job-evidence" open>' in page
    assert "Evidence missing</strong> · Garden planning" in page
    assert "Supported</strong> · Python" in page
    assert 'id="learning-dialog"' not in page


def test_guided_course_popup_recomputes_for_the_submitted_role(sample):
    client, path = sample
    form = {"job_setup": "true", "message": "Check job match", "company": "Newco",
            "jd": "Required Qualifications\n- Python\n- Salesforce CRM\n- 3+ years of B2B sales experience"}
    response = client.post(path + "/chat", data=form)
    assert response.headers["location"] == path + "#express-learning"
    page = client.get(path).text
    assert '<dialog id="learning-dialog"' in page
    assert 'data-current-score="33" data-projected-score="67"' in page
    assert "1 other requirement still needs evidence." in page
    assert "/learn/lead-management-in-salesforce" in page
    assert 'rel="noopener noreferrer"' in page

    response = client.post(path + "/chat", data={**form, "company": "Corrected company name"})
    assert response.headers["location"] == path + "#express-learning"
    assert "Corrected company name" in client.get(path).text

    response = client.post(path + "/chat", data={**form, "jd": "Python"})
    assert response.headers["location"] == path + "#job-match"
    assert 'id="learning-dialog"' not in client.get(path).text


@pytest.mark.parametrize(("resume_skill", "requirement", "supported"), [
    ("Salesforce", "Salesforce CRM", True),
    ("Salesforce CRM", "Salesforce", True),
    ("HubSpot", "HubSpot CRM", True),
    ("Salesforce", "HubSpot CRM", False),
    ("The manager configured Salesforce CRM", "Salesforce CRM", False),
    ("Completed a Salesforce CRM course", "Salesforce CRM", False),
    ("Excel", "Microsoft Excel", True),
    ("Excel", "MS Excel", True),
    ("GA4", "Google Analytics 4", True),
    ("Built dashboards in Power BI", "Microsoft Power BI", True),
    ("Google Analytics 4", "GA4", True),
    ("Planned usability testing with eight participants.", "Foundational knowledge of usability testing", True),
])
def test_skill_evidence_prevents_irrelevant_training(resume_skill, requirement, supported):
    rows, score = match_jd(requirement, [{"text": resume_skill}], [], None)
    assert score == (100 if supported else 0)
    assert bool(suggest_courses(rows)) is not supported


def test_sales_projection_leaves_years_and_credentials_outstanding(sample):
    client, path = sample
    page = check_match(client, path, "Required Qualifications\n- Python\n- Salesforce CRM\n"
                       "- 3+ years of B2B sales experience\n- Salesforce Administrator certification")
    assert "25% JD evidence coverage" in page
    assert 'data-projected-score="50"' in page
    assert page.count("https://www.coursera.org/learn/") == 1
    assert "Lead Management in Salesforce" in page


def test_semantic_overlap_in_generic_experience_wording_does_not_raise_score():
    baseline = [{"text": "Enterprise Account Executive with experience at Example Company."}]
    rows, score = match_jd("3+ years of enterprise sales experience", baseline, [], lambda texts: [[1.0] for _ in texts])
    assert rows[0]["status"] == "Evidence missing"
    assert score == 0
