from difflib import SequenceMatcher
from hashlib import sha256
import os
import re
from pathlib import Path
from secrets import compare_digest, token_urlsafe
from typing import Literal
from uuid import UUID, uuid4

from fastapi import Depends, FastAPI, Form, HTTPException, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import RedirectResponse, Response
from fastapi.templating import Jinja2Templates
from google.api_core.exceptions import GoogleAPICallError
from google.cloud import firestore
from starlette.exceptions import HTTPException as StarletteHTTPException

from agents import (CLEAR_TARGET, LEAD_REQUEST, ResumeCoach, choose_section, company_reply, evidence_coverage, generate,
                    requested_bullet, target_company)
from job_requirements import looks_like_posting
from learning import suggest_courses
from parsing import BULLET, MAX_TEXT, MAX_UPLOAD, ResumeImportError, ScanUnavailable, parse_resume, run_pdf_job
from resume_export import resume_docx, resume_pdf
from resume_structure import confirmed_statement, structure_section
from storage import (apply_proposal, create_resume, job_changes, read, refresh_match, resume_version, save_turn,
                     selectable_changes, version_evidence)

templates = Jinja2Templates(directory=Path(__file__).parent)
templates.env.filters["resume_bullet"] = lambda line: BULLET.sub("", line, count=1)
SESSION_COOKIE = "careerflow_session"
SESSION_TOKEN = re.compile(r"[\w-]{43}", re.ASCII)
MAX_REQUEST_BODY = MAX_UPLOAD + 64 * 1024
MATCH_RUBRIC = 3
SAMPLE_RESUME = [
    {"title": "Summary", "text": "Avery Brooks\nBackend engineer with experience building and supporting Python APIs."},
    {"title": "Experience", "text": "Birch Systems | Backend Engineer\n- Supported a FastAPI rollout by reviewing logs.\n"
                                     "- Developed Python scripts to automate deployment checks."},
    {"title": "Skills", "text": "Python\nFastAPI\nDocker"},
]
SAMPLE_JD = "Backend Engineer\n\nRequired Qualifications\n- FastAPI\n- Python\n- Kubernetes"


def session_digest(token):
    return sha256(token.encode()).hexdigest()


def session_token(request):
    token = request.cookies.get(SESSION_COOKIE, "")
    return token if SESSION_TOKEN.fullmatch(token) else None


def set_session_cookie(response, request, token):
    response.set_cookie(SESSION_COOKIE, token, httponly=True, samesite="strict",
                        secure=request.url.scheme == "https")


def workspace_back(path):
    if path in {"/resumes", "/resumes/sample"}:
        return "/"
    return path.split("/proposals/", 1)[0].split("/download/", 1)[0].removesuffix("/preview").removesuffix("/chat")


def recent_turns(resume, count=18):
    query = resume.collection("turns").order_by("created", direction=firestore.Query.DESCENDING).limit(count)
    return [snapshot.to_dict() for snapshot in query.stream()]


def match_snapshot(revision, company, matches, score, note):
    return {"job_revision": revision, "company": company, "score": score, "rubric": MATCH_RUBRIC,
            "matches": [{**row, "evidence": row["evidence"][:1000]} for row in matches], "note": note.strip()}


async def submitted_target_fields(request: Request):
    return {"company", "jd"}.intersection(await request.form())


def section_diff(before, after):
    old, new = before.splitlines(), after.splitlines()
    if max(len(old), len(new)) > 500:
        return [(before, after)] if before != after else []
    edits = SequenceMatcher(None, old, new, autojunk=False).get_opcodes()
    return [
        ("\n".join(old[a:b]), "\n".join(new[c:d]))
        for operation, a, b, c, d in edits if operation != "equal"
    ]


def saved_sections(resume, version, current):
    if not 1 <= version <= current:
        raise HTTPException(404, "This resume version could not be found.")
    return read(resume_version(resume, version))["sections"]


def create_app(db=None, coach=None):
    if db is None:
        project = os.environ.get("GOOGLE_CLOUD_PROJECT")
        if not project and not os.environ.get("FIRESTORE_EMULATOR_HOST"):
            raise RuntimeError("Set FIRESTORE_EMULATOR_HOST for local use or GOOGLE_CLOUD_PROJECT for Cloud Firestore.")
        db = firestore.Client(project=project or "demo-careerflow")
    if coach is None:
        coach = ResumeCoach(intent_model=generate)
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, max_body_size=MAX_REQUEST_BODY)

    def workspace(request: Request, resume_id: UUID):
        token = session_token(request)
        if not token:
            raise HTTPException(404, "This workspace is unavailable in this browser session.")
        resume = db.collection("resumes").document(resume_id.hex)
        state = read(resume)
        if not compare_digest(state.get("owner", ""), session_digest(token)):
            raise HTTPException(404, "This workspace is unavailable in this browser session.")
        return resume, state

    def render(request, status=200, **context):
        return templates.TemplateResponse(request, "resume.html", context, status_code=status,
                                          headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})

    @app.exception_handler(StarletteHTTPException)
    def show_error(request, error):
        path = request.url.path
        back = workspace_back(path)
        if error.status_code == 404 and (error.detail.startswith("This workspace") or (back == path and not request.url.query)):
            back = "/"
        return render(request, error.status_code, error=error.detail, back=back)

    @app.exception_handler(RequestValidationError)
    def invalid_form(request, error):
        problem = error.errors()[0]
        field = problem["loc"][-1]
        if problem["loc"][0] == "path":
            return render(request, 404, error="This workspace link is invalid.", back="/")
        if problem["loc"][0] == "query":
            detail = "Choose a valid version from the workspace."
        elif problem["type"] == "string_too_long" and field == "jd":
            detail = "Keep the job description under 12,000 characters."
        elif field == "file":
            detail = "Choose a PDF or DOCX file to upload."
        else:
            detail = "Check the form values and try again from the workspace."
        return show_error(request, StarletteHTTPException(422, detail))

    @app.exception_handler(GoogleAPICallError)
    def database_error(request, _error):
        return render(request, 503, error="Storage is unavailable. Retry when it reconnects.",
                      back=workspace_back(request.url.path))

    @app.get("/")
    def home(request: Request):
        response = render(request)
        if not session_token(request):
            set_session_cookie(response, request, token_urlsafe(32))
        return response

    def open_workspace(request, filename, sections, jd="", import_details=None):
        existing_token = session_token(request)
        token = existing_token or token_urlsafe(32)
        resume_id = create_resume(db, filename, sections, session_digest(token), jd, import_details)
        response = RedirectResponse(f"/resumes/{resume_id}", status_code=303)
        if not existing_token:
            set_session_cookie(response, request, token)
        return response

    @app.post("/resumes/sample")
    def sample(request: Request):
        return open_workspace(request, "Avery Brooks — Sample Resume", SAMPLE_RESUME, SAMPLE_JD)

    @app.post("/resumes")
    def upload(request: Request, file: UploadFile):
        details = {}
        try:
            data = file.file.read(MAX_UPLOAD + 1)
            sections = parse_resume(file.filename or "", data, details=details)
        except ScanUnavailable as error:
            raise HTTPException(503, str(error)) from error
        except ResumeImportError as error:
            raise HTTPException(422, str(error)) from error
        filename = Path(file.filename.replace("\\", "/")).name[:160]
        return open_workspace(request, filename, sections, import_details=details)

    @app.get("/resumes/{resume_id}")
    def view_resume(request: Request, access=Depends(workspace), version: int | None = None, compare: int | None = None):
        return render_workspace(request, *access, version=version, compare=compare)

    def render_workspace(request, resume, state, *, version=None, compare=None, job_error=None, job_input=None):
        current = state["active"]
        selected = current if version is None else version
        if not 1 <= selected <= current:
            raise HTTPException(404, "This resume version could not be found.")
        saved = read(resume_version(resume, selected))
        sections = saved["sections"]
        changes = None
        if compare is not None:
            if not 1 <= compare <= current:
                raise HTTPException(404, "This comparison version could not be found.")
            older = read(resume_version(resume, compare))["sections"]
            changes = [(item["title"], previous["text"], item["text"], section_diff(previous["text"], item["text"]))
                       for previous, item in zip(older, sections) if previous["text"] != item["text"]]
        turns = recent_turns(resume)
        job_match = state.get("job_match") or next((turn for turn in turns if turn.get("score") is not None), None)
        if not state.get("jd") or (job_match and job_match.get("job_revision", 0) != state.get("job_revision", 0)):
            job_match = None
        if selected == current and job_match and (job_match.get("evidence_stale")
                                                  or job_match.get("rubric") != MATCH_RUBRIC or "note" not in job_match):
            evidence = version_evidence(resume, current, saved)
            rows, score, note = coach.score(state["jd"], evidence, [])
            job_match = match_snapshot(state.get("job_revision", 0), state.get("company", ""), rows, score, note)
            refresh_match(db.transaction(), resume, state, job_match)
        if job_match and job_match.get("score") is None:
            job_match = None
        courses, projected_score, remaining = [], None, 0
        if selected == current and job_match:
            rows = job_match["matches"]
            courses = suggest_courses(rows)
            gaps = {requirement for requirement, _ in courses}
            if gaps:
                projected_score = evidence_coverage(
                    {**row, "status": "Supported"} if row["requirement"] in gaps else row for row in rows
                )
                remaining = sum(not row["preferred"] and row["status"] != "Supported" and row["requirement"] not in gaps
                                for row in rows)
        import_notice = state.get("import_details") if selected == current == 1 and compare is None and not turns else None
        return render(request, 422 if job_error else 200, resume_id=resume.id, filename=state["filename"],
                      import_notice=import_notice,
                      current=current, version=selected, sections=sections, section_views=[structure_section(section) for section in sections],
                      changes=changes, compare=compare,
                      job=state, job_input=state if job_input is None else job_input, job_error=job_error, job_match=job_match,
                      chat_ready=bool(turns or job_match or request.query_params.get("chat") == "1"),
                      has_experience=choose_section("experience", sections) is not None,
                      turns=[turn for turn in reversed(turns) if not turn.get("job_setup")], courses=courses,
                      projected_score=projected_score, remaining=remaining)

    @app.get("/resumes/{resume_id}/download/{extension}")
    def download(extension: Literal["pdf", "docx"], access=Depends(workspace), version: int | None = None):
        resume, state = access
        selected = state["active"] if version is None else version
        sections = saved_sections(resume, selected, state["active"])
        prefer_one_page = state.get("import_details", {}).get("page_count") == 1
        render, media_type = (
            (resume_pdf, "application/pdf") if extension == "pdf" else
            (resume_docx, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
        )
        try:
            content = (run_pdf_job(render, sections, prefer_one_page)
                       if extension == "pdf" or prefer_one_page else render(sections))
        except ScanUnavailable as error:
            raise HTTPException(503, "PDF processing is busy. Retry the download in a moment.") from error
        name = re.sub(r"[^A-Za-z0-9._ -]", "-", Path(state["filename"]).stem).strip(" .-") or "resume"
        return Response(content, media_type=media_type, headers={
            "Content-Disposition": f'attachment; filename="{name}-v{selected}.{extension}"',
            "Cache-Control": "no-store",
        })

    @app.post("/resumes/{resume_id}/preview")
    def preview(access=Depends(workspace), base: int = Form(), section: int = Form(), text: str = Form()):
        resume, state = access
        if state["active"] != base:
            raise HTTPException(409, "A newer version was saved. Open it and try the edit again.")
        sections = read(resume_version(resume, base))["sections"]
        if not 0 <= section < len(sections):
            raise HTTPException(422, "Choose a section from this resume.")
        before = sections[section]["text"]
        text = text.replace("\r\n", "\n").strip()
        total = sum(len(item["text"]) for item in sections) - len(before) + len(text)
        if not text or total > MAX_TEXT:
            raise HTTPException(422, "Enter section text and keep the resume under 30,000 characters.")
        if text == before:
            raise HTTPException(422, "Change the section text before previewing.")
        proposal_id = uuid4().hex
        resume.collection("proposals").document(proposal_id).create({
            "base": base, "section": section, "title": sections[section]["title"],
            "before": before, "after": text, "job_revision": state.get("job_revision", 0),
        })
        return RedirectResponse(f"/resumes/{resume.id}/proposals/{proposal_id}", status_code=303)

    @app.post("/resumes/{resume_id}/chat")
    def chat(request: Request, access=Depends(workspace), message: str = Form(max_length=15000),
             company: str | None = Form(None, max_length=100), job_setup: bool = Form(False),
             jd: str | None = Form(None, max_length=12000), section: str = Form("", max_length=12),
             confirmed: str = Form("", max_length=500), target_fields: set[str] = Depends(submitted_target_fields)):
        resume, initial = access
        if job_setup and not (jd or "").strip():
            return render_workspace(request, resume, initial, job_error="Paste a job description before comparing.",
                                    job_input={"jd": jd or "", "company": company or ""})
        message, confirmed = message.strip(), confirmed.strip()
        if not message:
            raise HTTPException(422, "Enter a message before sending.")
        turns = recent_turns(resume)
        last = turns[0] if turns else {}
        pending = last.get("clarification")
        pending_request = last.get("clarification_request") or last.get("company_request")
        request_text = message
        pasted = re.split(r"(?:^|\n)[ \t]*(?:JD|Job description):\s*", message, maxsplit=1, flags=re.I)
        opening, _, body = message.partition("\n")
        starts_with_request = re.match(r"(?:(?:can|could|would) you\s+|please\s+)?"
                                       r"(?:tell me|summari[sz]e|research|edit|rewrite|shorten|cancel|"
                                       r"(?:update|improve|tailor|optimi[sz]e) (?:my|the))\b", opening, re.I)
        match_request = (pending_request if pending == "jd" else None) or "Match this job description"
        pasted_jd = False
        if len(pasted) == 2 and pasted[1].strip():
            request_text = pasted[0].strip() or match_request
            jd = pasted[1]
            pasted_jd = True
        elif body and looks_like_posting(body):
            request_text, jd = (opening.strip(), body) if starts_with_request else (match_request, message)
            pasted_jd = True
        elif body and not starts_with_request and (pending == "jd" or looks_like_posting(opening)):
            request_text, jd = match_request, message
            pasted_jd = True
        elif pending == "jd" and jd and re.fullmatch(r"(?:here (?:it is|you go)|use this|this one|here's the jd)[.!]?", message, re.I):
            request_text = pending_request
        if jd is not None and len(jd) > 12000:
            raise HTTPException(422, "Keep the job description under 12,000 characters.")
        inferred_company = target_company(request_text)
        reply_company = company_reply(message) if (pending == "company" or last.get("company_request")) and not inferred_company else ""
        if reply_company:
            request_text = pending_request
        # FastAPI treats an empty optional form value as None. An omitted key keeps its saved value.
        company = inferred_company or reply_company or ((company or "").strip() if "company" in target_fields else None)
        jd = jd.strip() if jd is not None else "" if "jd" in target_fields else None
        if CLEAR_TARGET.fullmatch(message):
            company, jd = "", ""
            request_text = message
        last_company = initial.get("company", "")
        if (company and last_company and company.casefold() != last_company.casefold()
                and not (job_setup or pasted_jd) and jd in {None, initial.get("jd", "")}):
            jd = ""
        saved = read(resume_version(resume, initial["active"]))
        sections = saved["sections"]
        if section and (not section.isdecimal() or not 0 <= int(section) < len(sections)):
            raise HTTPException(422, "Choose a section from this resume.")
        changes = job_changes(initial, company, jd)
        state = {**initial, **changes}
        base, revision = state["active"], state.get("job_revision", 0)
        baseline = version_evidence(resume, base, saved)
        previous = None
        same_context = last.get("job_revision", 0) == revision and last.get("base") == base
        if same_context and last.get("proposal"):
            candidate = read(resume.collection("proposals").document(last["proposal"]))
            if candidate["base"] == base and "applied" not in candidate:
                previous = candidate
        selected = int(section) if section else choose_section(request_text, sections)
        if same_context and (pending == "employer_evidence" or any(item.get("employer") for item in last.get("evidence", []))):
            workplace = re.fullmatch(r"(?:and\s+)?at\s+(.{1,100}?)[.!?]*", message, re.I)
            if workplace:
                request_text = f"What did I do at {workplace[1]}?"
        if same_context and pending == "evidence" and company_reply(message) and len(message.split()) <= 4:
            request_text = f"What evidence do I have for {message.rstrip('.!?')}"
        if same_context and pending == "section":
            label = re.split(r"[,.;!?]", message.casefold(), maxsplit=1)[0].strip()
            label = label.removeprefix("the ").removesuffix(" please").removesuffix(" section")
            labels = {item["title"].casefold() for item in sections}
            named_section = choose_section(label, sections) if label in labels | {
                "experience", "skills", "summary", "projects", "education"} else None
            bullet = requested_bullet(message, label)
            if bullet is not None and LEAD_REQUEST.search(pending_request or ""):
                selected = named_section if named_section is not None else selected
                request_text = "Lead with the last bullet" if bullet == -1 else f"Lead with bullet {bullet}"
            elif named_section is not None or (section and message.casefold().rstrip(".!") in {"this one", "this section", "yes"}):
                selected = named_section if named_section is not None else selected
                request_text = pending_request
        if same_context and pending == "bullet":
            choice = re.fullmatch(r"(?:(?:[\w -]{1,50}),\s*)?(?:(?:bullet|line)\s*#?\s*)?"
                                  r"(\d{1,5})(?:[.!]|[.,]\s+(.+))?", message, re.I)
            if choice:
                selected = last.get("section") if selected is None else selected
                request_text = f"Edit bullet {choice[1]}. {choice[2] or pending_request}"
        if selected is None and re.search(r"\b(tailor|optimi[sz]e)\b", request_text, re.I):
            selected = choose_section("experience", sections)
        reply_to_question = bool(same_context and last.get("needs_fact"))
        if (not confirmed and reply_to_question and len(message) <= 500
                and re.match(r"^(?:yes[, ]+)?I\s+", message, re.I) and confirmed_statement(message)):
            confirmed = message
        if confirmed and reply_to_question:
            selected = last.get("section") if selected is None else selected
        if confirmed and selected is None:
            raise HTTPException(422, "Choose the section this confirmed fact belongs to.")
        section_facts = {}
        for turn in turns:
            if turn.get("confirmed") and turn.get("base") == base:
                section_facts.setdefault(turn.get("section"), []).append(turn["confirmed"])
        if confirmed:
            section_facts.setdefault(selected, []).insert(0, confirmed)
            if reply_to_question:
                request_text = last.get("clarification_request") or "Use the confirmed fact in the requested edit"
        if not previous and same_context and last.get("matches") and message.casefold().rstrip(".?!") == "why":
            request_text = "What are the gaps?"
        result, metrics = coach.respond(request_text, state.get("company", ""), state.get("jd", ""),
                                        selected, sections, baseline, section_facts, previous, [],
                                        confirmed)
        if job_setup and result.score is None:
            return render_workspace(request, resume, initial,
                                    job_error="Include the role’s required skills or qualifications so we can score the match.",
                                    job_input={"jd": jd, "company": company or ""})
        if result.section is not None:
            selected = result.section
        match = match_snapshot(revision, state.get("company", ""), result.matches, result.score, result.match_note)
        data = {
            "message": message, "answer": result.answer, "agents": result.agents,
            "sources": result.sources, **match, "base": base,
            "section": selected, "confirmed": confirmed, "metrics": metrics,
            "needs_fact": result.needs_fact,
            "created": firestore.SERVER_TIMESTAMP,
        }
        if result.evidence:
            data["evidence"] = result.evidence
        if job_setup:
            data["job_setup"] = True
        if result.score is not None:
            changes["job_match"] = match
        if result.clarification or result.needs_fact:
            data["clarification"] = result.clarification or "fact"
            data["clarification_request"] = request_text
        if result.review and previous:
            data["proposal"] = last["proposal"]
        proposal = None
        if result.draft and selected is not None:
            after = result.draft.after
            before = sections[selected]["text"]
            if sum(len(item["text"]) for item in sections) - len(before) + len(after) > MAX_TEXT:
                data["answer"] = "The proposal would exceed the resume length limit."
            else:
                data["proposal"] = uuid4().hex
                proposal = {
                    "base": base, "job_revision": revision, "section": selected,
                    "title": sections[selected]["title"], "before": before, "after": after,
                    "reason": result.draft.reason, "source": result.draft.source,
                    "confirmed_facts": section_facts.get(selected, [])[:8], "focus": result.focus,
                }
        save_turn(db.transaction(), resume, initial, changes, data, proposal)
        anchor = "conversation"
        if ((job_setup or changes.get("job_revision") or not initial.get("job_match")) and not data.get("proposal")
                and result.score is not None and suggest_courses(result.matches)):
            anchor = "express-learning"
        elif job_setup:
            anchor = "job-match"
        return RedirectResponse(f"/resumes/{resume.id}#{anchor}", status_code=303)

    @app.get("/resumes/{resume_id}/proposals/{proposal_id}")
    def proposal(request: Request, proposal_id: UUID, access=Depends(workspace)):
        resume, state = access
        change = read(resume.collection("proposals").document(proposal_id.hex))
        stale = state["active"] != change["base"] or state.get("job_revision", 0) != change.get("job_revision", 0)
        if "applied_after" in change:
            change["after"] = change["applied_after"]
        return render(request, proposal=change, proposal_id=proposal_id.hex,
                      changed_lines=section_diff(change["before"], change["after"]),
                      choices=selectable_changes(change["before"], change["after"]) if not stale else [],
                      resume_id=resume.id, stale=stale)

    @app.post("/resumes/{resume_id}/proposals/{proposal_id}/apply")
    def apply(proposal_id: UUID, access=Depends(workspace), select_edits: bool = Form(False),
              selected_changes: list[int] | None = Form(None)):
        resume, _ = access
        proposal_ref = resume.collection("proposals").document(proposal_id.hex)
        selected = set(selected_changes or ()) if select_edits or selected_changes is not None else None
        apply_proposal(db, resume, proposal_ref, selected)
        return RedirectResponse(f"/resumes/{resume.id}", status_code=303)

    return app
