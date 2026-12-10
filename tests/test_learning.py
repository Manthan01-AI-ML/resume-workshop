from fastapi.testclient import TestClient
from google.cloud.firestore import Client
import pytest

from agents import ResumeCoach
from app import create_app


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
])
def test_express_learning_uses_the_missing_skill(sample, requirement, course):
    client, path = sample
    page = check_match(client, path, f"Required Qualifications\n- Python\n- {requirement}")
    assert "Close skill gaps with Express learning" in page
    assert course in page and "https://www.coursera.org/learn/" in page
    assert "Practice task" in page
    assert 'data-projected-score="100"' in page
    assert "If you add supporting evidence" in page
    assert "50% JD evidence coverage" in page
    assert "Version 1" in page


@pytest.mark.parametrize("jd", [
    "Required Qualifications\n- Kubernetes or Python",
    "Required Qualifications\n- 3+ years of production Kubernetes experience",
    "Required Qualifications\n- Certified Kubernetes Administrator (CKA)",
    "Required Qualifications\n- Python\n\nPreferred Qualifications\n- Kubernetes",
    "Required Qualifications\n- Garden planning",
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


def test_match_opens_the_learning_results_automatically(sample):
    client, path = sample
    response = client.post(path + "/chat", data={"message": "Check job match"})
    assert response.headers["location"] == path + "#express-learning"
    result = client.get(path).text
    assert 'id="express-learning"' in result
    assert "20,000+ learners enrolled, as reported by Coursera" in result
