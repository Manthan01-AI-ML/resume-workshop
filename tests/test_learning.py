from fastapi.testclient import TestClient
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


def test_new_confirmation_hides_old_suggestions_until_match_is_refreshed(sample):
    client, path = sample
    assert "Fundamentals of Kubernetes Deployment" in check_match(client, path)
    response = client.post(path + "/chat", data={
        "message": "Tell me about my resume",
        "section": "1",
        "confirmed": "I built Kubernetes deployment checks.",
    })
    assert response.status_code == 303
    assert "Fundamentals of Kubernetes Deployment" not in client.get(path).text
    after = check_match(client, path)
    assert "100% JD evidence coverage" in after
    assert "Close skill gaps with Express learning" not in after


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
    assert "20,000+ learners enrolled, as reported by Coursera" in result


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
