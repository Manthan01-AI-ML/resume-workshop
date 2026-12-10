from concurrent.futures import ThreadPoolExecutor
import re

import pytest
from fastapi.testclient import TestClient
from google.api_core.exceptions import ServiceUnavailable

from app import SESSION_COOKIE, create_app, section_diff
from agents import Draft, verify_draft
from parsing import ResumeImportError, parse_resume
from test_flow import preview, resume_file, upload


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


def test_parallel_first_imports_share_the_session_from_the_upload_page(browser):
    assert browser.get("/").status_code == 200
    token = browser.cookies.get(SESSION_COOKIE)
    assert token
    files = [resume_file("pdf"), resume_file("docx")]

    def post_resume(extension, data):
        with TestClient(browser.app, cookies={SESSION_COOKIE: token}, follow_redirects=False) as tab:
            reply = tab.post("/resumes", files={"file": (f"resume.{extension}", data)})
            assert reply.status_code == 303
            return reply.headers["location"]

    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(post_resume, "pdf", files[0])
        second = pool.submit(post_resume, "docx", files[1])
        paths = [first.result(timeout=10), second.result(timeout=10)]
    assert paths[0] != paths[1]
    assert all(browser.get(path).status_code == 200 for path in paths)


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


@pytest.mark.parametrize("streamed", [False, True])
def test_multipart_request_limit_is_enforced_before_import(browser, monkeypatch, streamed):
    import app

    def unexpected_import(*args):
        pytest.fail("Oversized requests should stop before resume import")

    monkeypatch.setattr(app, "parse_resume", unexpected_import)
    chunk = b"x" * 65536
    start = b'--resume\r\nContent-Disposition: form-data; name="file"; filename="resume.pdf"\r\n\r\n'
    parts = [start, *([chunk] * 67), b"\r\n--resume--\r\n"]
    response = browser.post("/resumes", content=iter(parts) if streamed else b"".join(parts),
                            headers={"Content-Type": "multipart/form-data; boundary=resume"})
    assert response.status_code == 413


@pytest.mark.parametrize("same_proposal,expected", [(True, [303, 303]), (False, [303, 409])])
def test_simultaneous_apply_saves_one_version(browser, same_proposal, expected):
    path = upload(browser)
    first = preview(browser, path)
    second = first if same_proposal else preview(browser, path, "Documented the deployment.")

    def apply(proposal):
        with TestClient(browser.app, cookies=browser.cookies, follow_redirects=False) as client:
            return client.post(f"{proposal}/apply").status_code

    with ThreadPoolExecutor(max_workers=2) as clients:
        assert sorted(clients.map(apply, (first, second))) == expected
    assert browser.get(f"{path}?version=2").status_code == 200
    assert browser.get(f"{path}?version=3").status_code == 404


def test_rejected_confirmation_does_not_change_target_job(browser):
    path = upload(browser)
    proposal = preview(browser, path)
    response = browser.post(f"{path}/chat", data={"message": "Hello", "company": "Example",
                                                  "jd": "Rust", "confirmed": "I owned the rollout."})
    assert response.status_code == 422
    assert browser.post(f"{proposal}/apply").status_code == 303


def test_chat_rejects_a_result_when_resume_changes_before_save(browser, monkeypatch):
    import app

    path = upload(browser)
    proposal = preview(browser, path)
    original = app.save_turn

    def save_after_apply(*args):
        with TestClient(browser.app, cookies=browser.cookies, follow_redirects=False) as client:
            assert client.post(f"{proposal}/apply").status_code == 303
        return original(*args)

    monkeypatch.setattr(app, "save_turn", save_after_apply)
    response = browser.post(f"{path}/chat", data={"message": "Summarize my resume", "company": "New target"})
    assert response.status_code == 409
    current = browser.get(path).text
    assert "Version 2" in current
    assert "Summarize my resume" not in current
    assert "New target" not in current


@pytest.mark.parametrize("provider", ["lever", "ashby"])
def test_named_company_can_use_other_public_job_boards(monkeypatch, provider):
    import agents
    import httpx

    def get(url, *, timeout):
        request = httpx.Request("GET", url)
        if f"api.{provider}" not in url:
            return httpx.Response(404, request=request, json={})
        host = "jobs.lever.co" if provider == "lever" else "jobs.ashbyhq.com"
        title, link = ("text", "hostedUrl") if provider == "lever" else ("title", "jobUrl")
        jobs = [{title: "Marketing Lead", link: f"https://{host}/example/a"},
                {title: "Data Scientist", link: f"https://{host}/example/b", "descriptionPlain": "Python and SQL"},
                {title: "Data Scientist", link: f"https://{host}/another-employer/c"}]
        return httpx.Response(200, request=request, json=jobs if provider == "lever" else {"jobs": jobs})

    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    monkeypatch.setattr(agents, "greenhouse_sources", lambda *args: [])
    monkeypatch.setattr(httpx, "get", get)
    agents.search_company.cache_clear()
    try:
        sources = agents.search_company("Example", "data scientist")
    finally:
        agents.search_company.cache_clear()
    assert [source["title"] for source in sources] == ["Data Scientist", "Marketing Lead"]
    assert sources[0]["text"] == "Python and SQL"


@pytest.mark.parametrize("message,company", [
    ("Tailor my CV for Salesforce please", "Salesforce"),
    ("I'm applying to Accenture as a financial analyst.", "Accenture"),
    ("Customize my resume for The Walt Disney Company.", "The Walt Disney Company"),
])
def test_natural_company_requests(message, company):
    from agents import target_company

    assert target_company(message) == company


def test_unknown_company_can_continue_with_a_pasted_jd(browser):
    from agents import ResumeCoach
    from google.cloud.firestore import Client

    searches = []

    def search(company, role):
        searches.append((company, role))
        return []

    def rewrite(schema, *args, **kwargs):
        return schema(after="Contributed to a FastAPI rollout.", reason="Leads with relevant experience.")

    coach = ResumeCoach(search=search, model=rewrite, embed=lambda texts: [[1.0] for _ in texts])
    with TestClient(create_app(Client(project="demo-careerflow-test"), coach=coach), follow_redirects=False) as client:
        path = upload(client)
        assert client.post(f"{path}/chat", data={"message": "Optimize my resume for Example as a financial analyst."}).status_code == 303
        assert "Paste the job description" in client.get(path).text
        assert client.post(f"{path}/chat", data={"message": "JD: FastAPI\nPython"}).status_code == 303
        page = client.get(path).text
        assert "100% JD evidence coverage" in page
        assert "This is based on the JD" in page
        assert "Review proposal" in page
    assert searches == [("Example", "financial analyst"), ("Example", "financial analyst")]


@pytest.mark.parametrize("after", ["Documented Kubernetes deployment steps.", "Documented Docker and AWS deployment steps."])
def test_rewrite_cannot_add_unconfirmed_tools(after):
    draft = Draft(after, "more specific", "Documented Docker deployment steps.")
    assert not verify_draft(draft, [])


def test_confirmed_tool_can_be_added():
    draft = Draft("Documented Docker and Kubernetes deployment steps.", "include confirmed work", "Documented Docker deployment steps.")
    assert verify_draft(draft, ["I also documented Kubernetes deployment steps."])


@pytest.mark.parametrize("carried_jd", [{}, {"jd": "FastAPI"}])
def test_switching_company_does_not_use_the_previous_role_jd(carried_jd):
    from agents import ResumeCoach
    from google.cloud.firestore import Client

    coach = ResumeCoach(search=lambda *args: [], embed=lambda texts: [[1.0] for _ in texts])
    with TestClient(create_app(Client(project="demo-careerflow-test"), coach=coach), follow_redirects=False) as client:
        path = upload(client)
        assert client.post(f"{path}/chat", data={"message": "Check job match", "company": "Oldco", "jd": "FastAPI"}).status_code == 303
        response = client.post(f"{path}/chat", data={"message": "Optimize my resume for Newco", **carried_jd})
        assert response.status_code == 303
        page = client.get(path).text
    assert "Paste the job description" in page
    assert re.search(r'<textarea id="jd"[^>]*></textarea>', page)
    assert 'id="job-match"' in page and 'Continue to chat' not in page


@pytest.mark.parametrize("resume,requirement,expected", [
    ("No experience with Azure Sentinel. Maintained triage notes.", "Azure Sentinel", "Evidence missing"),
    ("I have never used Sentinel.", "Sentinel", "Evidence missing"),
    ("Used Splunk; no experience with Sentinel.", "Splunk or Sentinel", "Supported"),
    ("Used Sentinel for alert triage.", "Sentinel", "Supported"),
])
def test_explicit_negation_does_not_count_as_skill_evidence(resume, requirement, expected):
    from agents import match_jd

    rows, score = match_jd(requirement, [{"text": resume}], [], lambda texts: [[1.0] for _ in texts])
    assert rows[0]["status"] == expected
    assert score == (100 if expected == "Supported" else 0)


def test_sample_opens_a_private_workspace_with_preloaded_jd(browser):
    assert "Try sample resume" in browser.get("/").text
    response = browser.post("/resumes/sample")
    assert response.status_code == 303
    path = response.headers["location"]
    page = browser.get(path).text
    assert "Avery Brooks" in page and "Compare resume" in page
    assert 'id="message"' not in page
    assert "Kubernetes" in page and "Birch Systems" in page
    other = TestClient(browser.app, follow_redirects=False)
    assert other.get(path).status_code == 404


@pytest.mark.parametrize("resume,expected,score", [
    ("Python\nSQL", "Supported", 100),
    ("Python\nNo experience with SQL", "Partial", 50),
    ("No experience with Python\nNo experience with SQL", "Evidence missing", 0),
])
def test_joint_skills_can_be_supported_across_different_resume_lines(resume, expected, score):
    from agents import match_jd

    rows, actual = match_jd("Proficiency in Python and SQL", [{"text": resume}], [], lambda texts: [[1.0] for _ in texts])
    assert rows[0]["status"] == expected
    assert actual == score


def test_matching_falls_back_to_labeled_exact_evidence_when_embeddings_fail():
    from agents import ResumeCoach

    def unavailable(_texts):
        raise OSError("embedding model unavailable")

    sections = [{"title": "Skills", "text": "Python\nNo experience with Kubernetes"}]
    result, _ = ResumeCoach(embed=unavailable).respond(
        "Check job match", "", "Python\nKubernetes", None, sections, sections, {}, None, [],
    )
    assert "Showing exact evidence only" in result.answer
    assert result.score == 50
    assert [row["status"] for row in result.matches] == ["Supported", "Evidence missing"]


@pytest.mark.parametrize("last_bullet", [
    "- Trained eight care coordinators.",
    "- Documented the rollout schedule.",
])
def test_combined_request_targets_a_named_experience_bullet(last_bullet):
    from agents import ResumeCoach

    coach = ResumeCoach(embed=None, search=lambda company, role: [{"title": "Hiring guidance", "text": "Be specific."}])
    before = ("- Developed Python scripts to automate deployment checks.\n"
              "- Supported a FastAPI rollout by reviewing logs.\n" + last_bullet)
    sections = [{"title": "Experience", "text": before}]
    result, metrics = coach.respond(
        "Research Google and tailor my experience to this JD. Start the rollout bullet with Reviewed.",
        "Google", "Python\nFastAPI\nKubernetes", 0, sections, sections, {}, None, [],
    )
    assert result.agents == ["Company Research & Optimization", "Job Description Matching", "Section Enhancement"]
    assert metrics["model_calls"] == 0
    if "rollout" in last_bullet:
        assert result.draft is None
        assert "Which bullet" in result.answer
    else:
        assert result.draft.after == before.replace(
            "Supported a FastAPI rollout by reviewing logs.", "Reviewed logs to support a FastAPI rollout.",
        )


def test_named_bullet_edit_does_not_use_the_first_compatible_bullet():
    from agents import ResumeCoach

    coach = ResumeCoach(embed=None)
    before = ("- Supported a billing audit by reviewing invoices.\n"
              "- Supported a FastAPI rollout by reviewing logs.")
    sections = [{"title": "Experience", "text": before}]
    result, _ = coach.respond(
        "Edit the FastAPI rollout bullet in my Experience. Start with Reviewed.",
        "", "Python\nFastAPI", 0, sections, sections, {}, None, [],
    )
    assert result.draft.after == before.replace(
        "Supported a FastAPI rollout by reviewing logs.", "Reviewed logs to support a FastAPI rollout.",
    )


@pytest.mark.parametrize("requirement,resume,expected", [
    ("Hands-on experience with dbt", "Built dbt models for revenue reporting.", "Supported"),
    ("Python 3.11+", "Used Python 3.10 in production.", "Partial"),
    ("Python 3.11+", "Used Python 3.12.2 in production.", "Supported"),
    ("Conducting customer interviews", "Interviewed 16 customers about onboarding.", "Supported"),
    ("Conducting customer interviews", "Summarized notes from customer interviews.", "Evidence missing"),
    ("Writing incident handoff documentation", "Documented incident handoffs during releases.", "Supported"),
    ("Bachelor's degree or higher in Computer Science or a related field",
     "Master of Science in Computer Applications", "Supported"),
    ("Bachelor's degree or higher in Computer Science or a related field",
     "Bachelor of Art History", "Evidence missing"),
    ("Experience building multi-agent systems or complex LLM orchestration",
     "Watched a course on multi-agent systems.", "Evidence missing"),
])
def test_matching_distinguishes_direct_and_related_evidence(requirement, resume, expected):
    from agents import match_jd

    rows, _ = match_jd(requirement, [{"text": resume}], [], None)
    assert rows[0]["status"] == expected


@pytest.mark.parametrize("source,rewrite", [
    ("Coordinated patient handoffs and recorded care documentation in Epic.",
     "Coordinated patient handoffs as a board-certified nurse."),
    ("Redesigned account setup in Figma.", "Redesigned account setup with Moqups."),
    ("Redesigned account setup in Figma.", "Supervised the team that redesigned account setup in Figma."),
    ("No experience with Sentinel. Maintained alert triage notes.",
     "Maintained alert triage notes and used Sentinel in production."),
])
def test_generated_edits_cannot_add_unverified_credentials_tools_or_ownership(source, rewrite):
    assert verify_draft(Draft(source, "", source), [])
    assert not verify_draft(Draft(rewrite, "", source), [])


def test_explicit_synonymous_verb_replacement_preserves_other_claims_without_model():
    from agents import ResumeCoach

    def unexpected_model(*args, **kwargs):
        pytest.fail("A targeted wording substitution requires no generation")

    sections = [{"title": "Experience", "text": "• Built 12 models in Python.\n• Wrote deployment guides."}]
    turn, metrics = ResumeCoach(model=unexpected_model).respond(
        "Rewrite the first Experience bullet. Start with Developed instead of Built. Preserve the metrics and tools.",
        "", "", None, sections, sections, {}, None, [],
    )
    assert metrics["model_calls"] == 0
    assert turn.draft.after == "• Developed 12 models in Python.\n• Wrote deployment guides."


def test_requested_action_first_rewrite_uses_the_original_contribution():
    from agents import ResumeCoach

    def unexpected_model(*args, **kwargs):
        pytest.fail("The requested action is already explicit in the source.")

    sections = [{"title": "Experience", "text": "• Supported a FastAPI rollout by reviewing logs."}]
    turn, metrics = ResumeCoach(model=unexpected_model).respond(
        "Make the first experience bullet more concise. Start with Reviewed.",
        "", "", None, sections, sections, {}, None, [],
    )
    assert metrics["model_calls"] == 0
    assert turn.draft.after == "• Reviewed logs to support a FastAPI rollout."


def test_jd_tailoring_surfaces_a_grounded_experience_preview_without_generation():
    from agents import ResumeCoach

    def unexpected_model(*args, **kwargs):
        pytest.fail("The supported JD requirement already has a suitable contribution.")

    sections = [{"title": "Experience", "text": "• Wrote guides.\n• Supported a FastAPI rollout by reviewing logs."}]
    coach = ResumeCoach(model=unexpected_model, embed=lambda texts: [[1.0] for _ in texts])
    turn, metrics = coach.respond(
        "Update my experience section to better match this job description", "", "FastAPI\nKubernetes", None,
        sections, sections, {}, None, [],
    )
    assert turn.score == 50 and metrics["model_calls"] == 0
    assert turn.draft.after == "• Reviewed logs to support a FastAPI rollout.\n• Wrote guides."


@pytest.mark.parametrize("source,proposal", [
    ("Read the dbt output; data engineers authored the models.", "Authored the dbt models."),
    ("Prepared totals; the accountant filed the returns.", "Filed the returns after preparing totals."),
    ("Published SCORM packages. Completed an xAPI course without using xAPI on a project.",
     "Published xAPI packages."),
    ("Documented WCAG 2.1 failures. WCAG 2.2 was on the roadmap.", "Documented WCAG 2.2 failures."),
    ("Reported a 9% decline in energy usage across 18 buildings.",
     "Reduced energy usage by 9% across 18 buildings."),
    ("Processed tickets for up to 180 attendees.", "Processed tickets for at least 180 attendees."),
    ("Reduced turnaround from 40 minutes to 30 minutes.", "Reduced turnaround by 30 minutes."),
])
def test_unverified_claim_cannot_reach_ai_preview(source, proposal):
    from agents import ResumeCoach

    sections = [{"title": "Experience", "text": f"• {source}"}]
    coach = ResumeCoach(model=lambda schema, *args, **kwargs: schema(after=proposal, reason="Model output."))
    turn, metrics = coach.respond("Rewrite the first Experience bullet.", "", "", None,
                                  sections, sections, {}, None, [])
    assert metrics["model_calls"] == 1
    assert turn.draft is None


@pytest.mark.parametrize("source,requirement,status", [
    ("Used SAP. No experience with Oracle SCM or demand sensing.", "Demand sensing", "Evidence missing"),
    ("Documented WCAG 2.1. WCAG 2.2 was on the roadmap.", "WCAG 2.2", "Evidence missing"),
    ("Published SCORM. Completed an xAPI webinar without using xAPI on a project.", "Hands-on experience with xAPI", "Evidence missing"),
    ("Built forecasts for 240 SKUs.", "Experience forecasting at least 500 SKUs", "Partial"),
    ("Trained customer service agents for 4 years.", "At least 3 years of nursing experience", "Evidence missing"),
    ("Trained at least 5 customer service agents at onboarding.", "At least 5 customer interviews", "Evidence missing"),
    ("Interviewed 7 customers about onboarding.", "At least 5 customer interviews", "Supported"),
    ("Provided nursing care for 2 years.", "At least 3 years of nursing experience", "Partial"),
    ("Provided nursing care for 4 years.", "At least 3 years of nursing experience", "Supported"),
    ("Provided nursing care for 2 years and worked retail for 4 years.", "At least 3 years of nursing experience", "Partial"),
    ("I have no nursing experience but worked in retail for 4 years.", "At least 3 years of nursing experience", "Evidence missing"),
    ("Interviewed 2 customers and surveyed 10 customers.", "At least 5 customer interviews", "Partial"),
    ("Built forecasts for up to 550 SKUs.", "Experience forecasting at least 500 SKUs", "Partial"),
    ("Interested in learning Kubernetes next year.", "Kubernetes", "Evidence missing"),
    ("Built web services without any Kubernetes exposure.", "Kubernetes", "Evidence missing"),
    ("I have no hands-on Kubernetes experience.", "Kubernetes", "Evidence missing"),
    ("I have no Kubernetes experience but built Python APIs.", "Python", "Supported"),
    ("Tested accessibility with axe DevTools.", "Deque axe", "Supported"),
    ("M.Ed. Instructional Design", "Instructional design degree", "Supported"),
    ("Flagged suspected duplicates in Koha. The systems librarian merged those records.",
     "Independently merging records in Koha", "Evidence missing"),
    ("Printed spine labels without assigning their Dewey numbers.", "Preparing spine labels", "Supported"),
    ("Used Axiell Collections in a workshop.", "Production use of Axiell Collections", "Partial"),
    ("Completed simulated vibration testing during onboarding. No vibration testing was performed for commercial shipments.",
     "Vibration testing for commercial shipments", "Partial"),
])
def test_matching_respects_qualification_context(source, requirement, status):
    from agents import match_jd

    rows, _ = match_jd(requirement, [{"text": source}], [], lambda texts: [[1.0] for _ in texts])
    assert rows[0]["status"] == status
