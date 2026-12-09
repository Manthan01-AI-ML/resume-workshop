import pytest
from fastapi.testclient import TestClient
from google.api_core.exceptions import ServiceUnavailable

from app import SESSION_COOKIE, create_app, section_diff
from agents import Draft, verify_draft
from parsing import ResumeImportError, parse_resume
from test_flow import browser, preview, resume_file, upload


@pytest.mark.parametrize("operation", ["view", "history", "compare", "preview", "chat", "proposal", "apply"])
def test_owner_session_required_for_workspace_operations(browser, operation):
    path = upload(browser)
    proposal = preview(browser, path)
    other = TestClient(browser.app, follow_redirects=False)
    upload(other, "docx")
    operations = {
        "view": ("GET", path, None),
        "history": ("GET", f"{path}?version=1", None),
        "compare": ("GET", f"{path}?compare=1", None),
        "preview": ("POST", f"{path}/preview", {"base": 1, "section": 1, "text": "Changed."}),
        "chat": ("POST", f"{path}/chat", {"message": "Summarize my resume"}),
        "proposal": ("GET", proposal, None),
        "apply": ("POST", f"{proposal}/apply", None),
    }
    method, url, data = operations[operation]
    response = other.request(method, url, data=data)
    assert response.status_code == 404
    assert "Supported a FastAPI rollout" not in response.text
    assert browser.get(f"{path}?version=2").status_code == 404


@pytest.mark.parametrize("scheme", ["http", "https"])
def test_session_cookie_is_http_only_and_secure_on_https(browser, scheme):
    client = TestClient(browser.app, base_url=f"{scheme}://testserver", follow_redirects=False)
    response = client.post("/resumes", files={"file": ("resume.pdf", resume_file("pdf"))})
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie
    assert ("; secure" in cookie) == (scheme == "https")
    assert client.get(response.headers["location"]).status_code == 200


def test_anonymous_session_cannot_open_prior_upload(browser):
    path = upload(browser)
    browser.cookies.delete(SESSION_COOKIE)
    assert browser.get(path).status_code == 404


def test_session_can_keep_more_than_one_resume(browser):
    first, second = upload(browser), upload(browser, "docx")
    assert first != second
    assert browser.get(first).status_code == browser.get(second).status_code == 200


@pytest.mark.parametrize("section", ["-1", "80", "words", "1.2", "000000000099"])
def test_invalid_section_does_not_change_job_or_invalidate_draft(browser, section):
    path = upload(browser)
    proposal = preview(browser, path)
    response = browser.post(f"{path}/chat", data={"message": "Check job match", "section": section,
                                                  "company": "Example", "jd": "Rust"})
    assert response.status_code == 422
    assert browser.post(f"{proposal}/apply").status_code == 303


@pytest.mark.parametrize("query,status", [("version=1", 200), ("version=0", 404), ("version=-1", 404),
                                          ("compare=0", 404), ("compare=18", 404), ("compare=word", 422)])
def test_history_query_boundaries(browser, query, status):
    assert browser.get(f"{upload(browser)}?{query}").status_code == status


@pytest.mark.parametrize("page", ["home", "workspace", "proposal"])
def test_resume_pages_use_private_response_headers(browser, page):
    path = upload(browser)
    url = {"home": "/", "workspace": path, "proposal": preview(browser, path)}[page]
    headers = browser.get(url).headers
    assert headers["cache-control"] == "no-store"
    assert headers["referrer-policy"] == "no-referrer"


def test_upload_storage_outage_links_back_to_home(browser, monkeypatch):
    import app

    def unavailable(*args):
        raise ServiceUnavailable("Test storage outage")

    monkeypatch.setattr(app, "create_resume", unavailable)
    response = browser.post("/resumes", files={"file": ("resume.pdf", resume_file("pdf"))})
    assert response.status_code == 503
    assert 'href="/">Go back</a>' in response.text


def test_large_repetitive_text_has_bounded_diff():
    before = "Python\n" * 2000
    after = "Python\n" * 1999 + "FastAPI\n"
    assert section_diff(before, after) == [(before, after)]
    assert section_diff(before, before) == []


def test_storage_setup_error_names_configuration(monkeypatch):
    monkeypatch.delenv("FIRESTORE_EMULATOR_HOST", raising=False)
    monkeypatch.delenv("GOOGLE_CLOUD_PROJECT", raising=False)
    with pytest.raises(RuntimeError, match="FIRESTORE_EMULATOR_HOST"):
        create_app()


@pytest.mark.parametrize("filename", ["resume.txt", "resume.doc", "resume.pdf.txt", "resume"])
def test_unsupported_extensions_rejected_even_with_valid_data(filename):
    with pytest.raises(ResumeImportError, match="Choose a PDF or DOCX"):
        parse_resume(filename, resume_file("pdf"))


@pytest.mark.parametrize("original,edited", [("Saved $5", "Saved €5"), ("Took 5ms", "Took 5s"),
                                             ("Improved by 5%", "Improved by 50%")])
def test_draft_does_not_change_reported_units_or_values(original, edited):
    assert not verify_draft(Draft(edited, "Clarify", original), [])
