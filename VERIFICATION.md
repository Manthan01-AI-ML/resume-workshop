# Careerflow assignment verification

Verified on localhost using Firestore Emulator, Qdrant local mode, BGE small embeddings, the public Greenhouse API and Qwen2.5 1.5B through llama.cpp. The browser regression suite uses synthetic resumes. A separate accuracy audit also used one private resume and its target posting locally.

The Chrome matrix runs 63 browser scenarios. Tests with exact output assertions inject controlled specialist responses. GitHub Actions publishes the automated test results for each commit.

## Structured extraction

A separate Chrome retest imported 12 labeled fictional resumes. It covered selectable and two-column PDFs, a three-page CV, Word resumes with paragraph and table layouts, a mixed digital and scanned PDF, two image-only PDFs including a sideways scan, and an undated resume. It checked section headings, job title and employer pairs, supplied dates, a representative duty per job, qualifications and institutions, skills, and layout at 1280 and 390 pixels. The same run verified manual Preview, Apply, reload, and history.

The retest caught three layout issues during development. A fixed midpoint mixed a wide left column with sidebar content. A wrapped skills phrase split into two chips, and repeated page headings appeared as extra roles. The import reads the gutter from recognized sidebar headings, rejoins wraps from the same native text block, and skips exact repeated mastheads at explicit page starts. The bundled English OCR recognizer preserved spaces that the previous model dropped on the noisy scan.

The app preserves ambiguous source lines for review and leaves missing dates empty. Scan quality and OCR language still affect what can be read. This is a local assignment verification with a labeled fixture set.

## PDF import hardening

- A scanned Skills sidebar can sit inside the overall bounding box of a wide selectable Experience block. The merge now checks for same-text overlap against individual selectable lines, preserving the sidebar heading and its Skills evidence.
- PDF opening, extraction, OCR rendering and closing run on one dedicated thread per process. Tests verify that two concurrent callers reach the same worker serially, that a full queue gives a retryable 503, and that a parsing failure releases capacity. A browser session established on the upload page can keep two parallel first imports accessible.
- An independent 18-case browser matrix went from 12 passing cases to 18. It included selectable PDFs, clean and low-quality scans, mixed text and images on the same page, tiled images, sideways scans, outlined text, mixed pages and DOCX. On the mixed fixtures the original selectable email and portfolio text remained verbatim and appeared once.
- The upload page shows the selected filename and an accessible pending status. Its receipt reports the extracted section names, which pages contributed OCR text, and any blank pages or large images that merit review. Blank separator pages are skipped when the rest of the file is readable. A nonblank unreadable page stops the import with its page number.
- OCR can misread similar characters or join words. The output remains editable. The size and page limits still apply, and when the local scan reader is busy the upload returns a retryable error.

## Reviewer workflow and evidence accuracy

- The first-run sample opens a private workspace with a fictional resume and a preloaded job description. It uses the same match and edit paths as an imported resume.
- An explicit phrase such as “No experience with Sentinel” no longer counts as support. Joint requirements can draw on different lines. A check for Python and SQL gets full credit only when both have evidence.
- If semantic retrieval is unavailable, the app shows exact evidence and labels that limited result. Browser and automated checks use synthetic resumes. The scoring rules are evidence heuristics and do not establish hiring outcomes.
- A separate local accuracy audit labeled 47 requirements before running the app across one real posting and eight fictional resume and job-description pairs. The labels distinguish direct evidence, partial evidence and missing evidence. Version requirements, credentials and implementation experience receive full credit only when their rule finds the corresponding evidence. The audit covers a small sample and does not establish accuracy on unseen postings.

## Company coverage and edit grounding

- Public role discovery was verified against Palantir on Lever, Linear on Ashby, and Figma and Anthropic on Greenhouse. A board without a matching employer slug is rejected. Web search with Tavily remains configurable.
- For an employer without a matched source, a pasted JD resumes the earlier request. A new employer does not inherit an unchanged JD from the previous employer. Tests cover both paths.
- Generated drafts must preserve the source's claim order, actors and qualifiers under a small set of approved wording transformations. The model cannot move a teammate's action onto the candidate, rebind a number to a different outcome, or turn training into deployment by reusing the same words. Candidate-confirmed facts follow a separate, explicit path.
- Match evidence excludes clauses that clearly describe another person's actions, planned work, or explicit denial. Some recognized task and tool paraphrases can support a requirement. Similarity alone supplies partial evidence, and the matcher retains uncertainty around specialized paraphrases it does not recognize.

## Release hardening

- FastAPI enforces a request-body limit before resume import. A separate 4 MB file limit still applies after multipart parsing.
- A chat turn, any new job context, and its proposal are written as one transaction. If another operation changes the resume version or job revision before save, the app returns a conflict and discards the stale result.
- Apply uses a guarded atomic batch. Concurrent requests for one proposal both resolve to the same save. Competing proposals create one version and return a conflict for the other request.

## Workspace and review UX

The browser run covered upload, both starter prompts, live JD matching, changed-line preview, Apply and saved-version comparison. A regression test checks that changed lines are shown immediately with the full section available on demand. At 1280px the chat and resume panels sat side by side with Send in view. At 390px the panels and before/after views stacked, the starter prompt opened the job fields, and neither page overflowed horizontally.

## Real-document regressions

| Reproduced failure | Observed after fixing |
|---|---|
| PDF line wraps and role headings were being counted as distinct Experience bullets. | The local real-document run imported 13 marked bullets. An ordinal rewrite targeted one marked bullet, preserved its employer heading and was applied and reloaded as Version 2. A synthetic regression fixture covers wrapped lines and employer-local reordering. |
| A pasted job PDF counted its introduction and company description as requirements. It also merged a bullet marker split across lines. | The qualifications parser recognized required and preferred sections and excluded the introduction, technology summary and application instructions. The live role file produced 9 required and 6 preferred rows. |
| Browser form submission sent CRLF line endings, which caused the full JD heading detector to miss the qualifications sections. | Both LF and CRLF regression fixtures pass. A fresh browser submission of the actual JD produced 9 required and 6 preferred rows, and the approved resume edit saved and reloaded as Version 2. |

Full-sentence coverage remains a conservative heuristic. Run the evidence rows against a focused technical checklist when reviewing the result. The percentage is not an ATS score or an estimate of hiring likelihood.

## Desktop audit fixes

| Reproduced failure | Observed after fixing |
|---|---|
| The assistant said a draft was ready, but no proposal existed when matching selected the section implicitly. | The implicit Experience edit created a review link in the live browser. |
| Clearing a saved company and JD kept the previous score. | Clearing the fields removed active context, labeled the earlier score as historical, and made the earlier proposal stale. Requests that omit both fields still retain saved context. |
| Error recovery linked to a missing resume or a POST-only chat route. | A missing resume returned to Upload, and chat validation or simulated storage errors returned to the resume. An Apply storage error preserved the preview and Version 1. |
| The optional Tavily adapter and model timeout needed controlled coverage. | A mocked Tavily response verified company/role-only query construction and HTTP(S) source filtering. A simulated model timeout left Version 1 intact with no proposal. A live Tavily account was not used. |

## Assignment requirements

| Requirement | Observed evidence |
|---|---|
| PDF and DOCX import | Both formats were uploaded in the browser. The same edit, preview, Apply and reload workflow worked on each. |
| Conversational router and coordination | A live request to research Stripe, match a JD and rewrite Experience listed all three specialists and produced a preview. Separate live requests verified the company-led edit, JD-only analysis and section-only rewrite. |
| Company Research & Optimization | The live turn returned Stripe's public careers board and relevant role links. The research is passed to the rewrite as context. Company searches without a matching board support a clear unavailable result, or broader lookup when Tavily is configured. |
| Job Description Matching | Live Qdrant retrieval found evidence for FastAPI and Python. Kubernetes was an evidence gap. The fixed rubric returned 67% for three required items, treating FastAPI or Flask as one item. The service can move a later relevant bullet up within the requested section. |
| Section Enhancement and rationale | The local model changed “Supported a FastAPI rollout by reviewing logs” to “Reviewed logs for a FastAPI rollout.” The before/after preview included the original evidence. The other Experience bullet and the Skills section were preserved. |
| Clarification and follow-up | In a live browser run, the app asked which part the candidate owned and whether impact was measured. “I owned the rollback plan” produced a scoped proposal. That proposal was applied. A controlled-model test verified that “Shorten that” uses the proposed bullet while retaining the original as evidence. |
| Persistence and bonus comparison | Applying the edit produced Version 2. Reload restored chat and saved content. The comparison rendered Version 1 and Version 2 side by side. |
| Required technologies | Browser runs exercised FastAPI, LangChain, local LLM, Firestore Emulator and Qdrant. The live run also used the public Greenhouse API. |

## Failure cases

| Case | Expected and observed behavior |
|---|---|
| Two-column source | Synthetic test kept the Experience bullet under its employer and Python/Firestore under Skills. Arbitrary layouts remain reviewable in the editor. |
| Image-only and missing text | OCR recovered an editable Experience section from a scanned fixture. The test allows OCR character misreads and checks the recovered structure. A nonblank unreadable second page produced a page-specific error. Invalid DOCX and blank edits were rejected. |
| Untrusted content and out-of-scope output | The model receives delimited source data and has no tools or save permissions. A controlled multiline model output that attempted to introduce another section produced no proposal and left the active version unchanged. Broad prompt-injection resistance was not benchmarked. |
| Missing JD or bullet | A JD match request without the JD and an out-of-range bullet reference each returned a specific clarification with no proposal. |
| Unsupported claims | Automated checks rejected invented metrics and broader ownership. The live clarification inserted only the candidate-confirmed ownership statement. These checks cover common patterns and cannot verify every semantic claim. |
| Research outage | A simulated timeout returned a labeled JD-only result and a scoped proposal. The connector received company and role fields only. |
| Job switch or concurrent preview | Tests rejected Apply after a job revision changed and after another proposal created a newer resume version. |
| Duplicate Apply | A second Apply redirected to the saved result and did not create Version 3. |

## Measured examples

- Final combined browser turn with company research, JD retrieval and one local model rewrite took **2,375 ms**, with **587 input tokens and 32 output tokens**.
- A fresh combined HTTP run took **1,016 ms**, with **585 input tokens and 32 output tokens**. The runs used different conditions and are individual examples.
- The ownership clarification was issued with **zero model calls**. An explicit candidate confirmation can be carried into a proposal without a second generative call.
- These are local observations. Hosted service cost, concurrent traffic, and production latency were not measured.

## Resilience rerun · 8 December 2026

- **47 pytest cases passed.** The new regressions cover invalid HTML form recovery, out-of-scope chat, match-only routing, invalid bullet references, wrapped JD bullets, signed and currency amounts, explicit ownership negation, PDF page limits, DOCX table order, Unicode, and upload and extracted-text limits. The suite also exercises controlled model, research, and storage failures.
- **9 successful Chrome upload and JD runs.** The matrix included a one-page PDF, a two-column PDF, a raster-only scan, a 20-page PDF, a DOCX with a merged table, a long DOCX, a Unicode DOCX, and two local real-world PDFs. JDs covered flat lists, alternatives, wrapped bullets, required and preferred sections, a posting with more than 10,000 characters, and the full Careerflow posting. Evidence counts were checked at 390 px or 1280 px with no horizontal overflow or page errors in the successful runs.
- **10 invalid uploads recovered in Chrome.** A zero-byte file, two corrupt files, an oversize upload, a 21-page PDF, a PDF with a blank second page, a locked PDF, a headings-only DOCX, a DOCX over the text limit and a DOCX over the expanded-size limit each returned an actionable error with a working way back to upload.
- **Review and persistence passed.** One live local-model proposal showed the before/after diff, applied, persisted after reload, and compared with Version 1. Reapplying the same proposal returned the saved result. Two competing Apply requests on fresh proposals returned one redirect and one conflict, leaving exactly two versions. One repeat-Apply check exceeded the initial five-second harness deadline while pytest shared the emulator. The serial rerun with a 20-second client timeout passed. This check does not establish a latency target.
- **Scope.** The tests used localhost, the Firestore emulator, a local model and a local embedding cache. Arbitrary layouts, multilingual OCR accuracy, exhaustive claim verification, hostile-input security and sustained production load remain outside the measured scope.

## Conversational follow-up retest

- **49 pytest cases passed** after adding the company follow-up and intent-switch regressions.
- A Chrome run uploaded a fresh PDF, summarized saved resume evidence, asked which company to research, reloaded, and accepted `open ai` as the company. The result rendered an excerpt from OpenAI's interview guide and linked to its roles. No edit proposal was created.
- The browser run passed in isolation after an initial upload timed out while the emulator was shared with pytest.

## Real-resume conversational retest

- **61 pytest cases passed.** New checks cover raw and labeled JD pastes, short or polite section replies, draft refinements, match-only and combined prompts, changing topics, and moving from the rationale to review without saving.
- A fresh Chrome session used the user's GenAI resume and the full Careerflow JD. It exercised both a topic switch and a completed company clarification, then pasted the JD into chat after reload. The UI displayed 15 requirements and 39% evidence coverage. A short gap question and an explicit request to avoid edits both left the resume unchanged.
- The conversation resolved an ambiguous edit, continued after a short section reply, showed the draft rationale, and surfaced review for “apply it.” Backing out did not save. Clicking Apply, reloading and comparing proved that only the third of 13 Experience bullets changed. The metrics and wording apart from the opening verb and punctuation were retained. Repeating Apply did not create another version.
- The Chrome format matrix passed again with 9 valid and 10 rejected uploads. Competing Apply requests yielded one save and one conflict. A separate localhost smoke check ran all three agents in one turn and verified each standalone route.

## Extended browser regression

The final Chrome run passed **63 of 63** named cases against the localhost app at 390 px or 1280 px. The cases covered 17 PDF and DOCX layouts, 18 JD variants, 18 rejected uploads with browser recovery, and 10 chat and version workflows. Major fixtures included a rotated PDF, a raster resume with a native letterhead, native Word lists, nested and merged Word tables, multilingual text, and a 250-entry resume. The separate pytest suite passed **68 cases**.

Word list items now retain their edit target markers, nested tables keep their contents, and sparse selectable PDF text no longer hides a fuller OCR result. Numbered and duplicate JD requirements are handled before scoring. Exact skill evidence can come from any imported line while the number of resume lines sent to the embedding model stays capped at 160. An out-of-range bullet request now stops before the rewrite model, including phrasing such as “the 999th Experience bullet” or “bullet 999 in Experience.”

The initial browser pass recorded one navigation timeout and one error-message expectation mismatch on a file with the wrong extension. The final serial rerun passed both. The live suite checks representative layouts, supported input limits, and local recovery. It does not measure arbitrary PDF fidelity, sustained traffic, or production latency.

## Submission closure

- Chrome ran `Optimize my resume for Google` on a synthetic Word resume. The app rendered Google's official hiring guidance, proposed the supported contribution as “Reviewed logs to support a FastAPI rollout,” and preserved the other Experience bullet. Apply, reload and compare succeeded. The separate Skills example reordered the candidate's existing data-science skills.
- A LangChain callback test observed `company_research` and `jd_matching` before `section_enhancement` and asserted that the enhancement stage received both results. The Chrome demo also exercised the combined workflow with live providers. The browser tested the accessible work-in-progress indicator. Responses display after processing completes.
- The submission package contains the five-minute narrated browser demo, regression matrix, detailed responsible-use statement, full visible chat history through export, and code-tool inputs. The trace scope and redactions are documented in the trace itself.

## Five-minute recording guide

1. **0:00–0:45** Upload a synthetic resume and show the parsed sections.
2. **0:45–2:00** Run the combined example in the README. Show hiring sources, the rubric and the evidence gap.
3. **2:00–3:10** Review evidence and diff, Apply, reload, and compare versions. Show the separate ownership clarification if time permits.
4. **3:10–4:25** Trace `app.py` → `agents.py` → `storage.py`. Explain why the model cannot write a resume version.
5. **4:25–5:00** Show the stale Apply or timeout result and the measured trade-off.

The app and emulator ran locally. Login, cloud deployment, load testing and complex arbitrary resume layouts remain outside the verified scope.
