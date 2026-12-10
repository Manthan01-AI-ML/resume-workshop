# Verification

Verified locally with FastAPI, the Firestore emulator, LangChain, Qdrant, and a local Qwen model. Exact-output and failure-path tests use controlled responses where needed.

| Check | Result |
| --- | --- |
| Automated tests | 298 tests passed locally with the Firestore emulator. [GitHub CI history](https://github.com/Manthan01-AI-ML/resume-workshop/actions/workflows/ci.yml) |
| Resume extraction | 347 Chrome checks passed across 12 labeled PDF and DOCX uploads and the manual edit flow. Fixtures included two-column, mixed, scanned, and rotated PDFs. |
| Import recovery | 18 of 18 browser cases passed, including locked, blank, corrupt, and oversized files. |
| Real resume | Desktop and mobile showed three jobs, two qualifications, five skill groups, and three projects in the correct sections. |
| Agent workflow | The Google prompt returned hiring guidance and a supported rewrite. A combined Stripe request exercised research, JD matching, and enhancement. |
| Save and reload | Preview showed the source line and proposed edit. Apply created Version 2, reload restored it, and version comparison showed the change. |
| Action verbs | A mixed-role resume yielded six proposed openings, including Spearheaded, Pioneered, Built, Demonstrated, Trained and Audited. The preview kept counts, tools and shared contributions. |
| Selective apply and downloads | Five of six edits were selected and saved in Version 2. Both downloads contained the five edits and retained the unselected wording. Tests cover invalid selections, history and ownership. A four-page PDF retained the last bullet and accented text. |

## Assignment checklist

| Requirement | Implementation |
| --- | --- |
| Any three of the four agents | Company Research & Optimization, JD Matching, and Section Enhancement. |
| Orchestration, context and state | LangChain routes multi-agent requests. Firestore stores the JD, chat, pending questions, proposals and versions. |
| Required stack | FastAPI, Firebase Firestore, LangChain, Qwen through an OpenAI-compatible endpoint, and Qdrant with local BGE embeddings. |
| Chat, file upload and edit review | PDF/DOCX upload, follow-ups, requirement evidence, a proposed wording preview with rationale, and explicit Apply. |
| Requested bonus behavior | Version comparison and a working status while a request runs. The course popup and saved-version exports are additional features. |
| Handover and AI disclosure | Setup and architecture in [README](README.md), plus [Responsible Use of AI](RESPONSIBLE_AI.md). The existing five-minute recording covers commit 04ccd96. |

## Failures that shaped the design

| Failure | Fix |
| --- | --- |
| Contact links leaked into Summary. Skills landed under Projects. | Read within each PDF section and pair dates with the job on the same row. |
| “Open AI” after “Which company?” lost the research intent. | Save the pending question and use the next short reply as the company. |
| A pasted posting with “What We Are Looking For” triggered a rewrite. | Use the same required and preferred headings for chat routing and scoring. Show a supported or related requirement and a gap in the chat reply. |
| “Make my Experience bullets more concise” could produce a nearly identical preview. | Require at least three words and ten percent of each proposed bullet to be removed. Check metrics and named tools in the visible before-and-after preview. |
| Unfamiliar questions could land on the generic help message or be mistaken for an edit. | Route clear phrases directly. For unfamiliar wording, classify into a supported action or clarify. An inferred edit asks a question. Chrome passed 12 turns with the local model, including English and Hinglish phrasing and an explicit Apply. |
| A rewrite could claim a teammate's work or introduce an unsupported metric. | Check who did the work and preserve the source qualifiers. Ask for confirmation when a missing fact matters. |
| A preview can become stale when the resume or JD changes. | Check the active resume version and job revision before Apply. Retrying the same proposal returns the existing save. |
| New uploads opened chat before the candidate had chosen a target job. | Ask for the JD on upload, show evidence coverage, then offer one-tap follow-ups. Invalid postings keep the previous match and any pending edits. |
| The exact Google optimization request could miss an edit after the Google JD was saved. | Reuse the matched bullet's existing action-first rephrasing for optimization requests. |

## Live chat simulations

50 Chrome cases passed across a private résumé tied to its actual job posting and synthetic engineering, marketing, and sales profiles. The checks looked at the assistant's reply separately from the user's input. They covered evidence-based selection answers, concise previews, short follow-ups, clarification, rejection of unsupported claims, course suggestions, company research, and Apply with reload. Across the changed lines, the private résumé went from 75 to 65 words, marketing from 45 to 29, and sales from 35 to 22. Synthetic workspaces were used for Apply checks.

The additional 150-prompt suite tests 60 JD and course combinations across 15 roles, 40 edit and validation scenarios, and 50 conversations covering answers, clarifications, previews, saves, and target changes. Prompts are distinct from the first 50. Cases check the assistant's reply, matching evidence, recommendation links, and whether a preview was created or saved as expected.

Match scores measure evidence against a specific JD. OCR quality varies with the source. The results cover the tested inputs and local workflows. Production traffic and multilingual OCR accuracy were outside this run.

## Express learning

The final smoke matrix ran 11 JD scenarios in Chrome, including scanned PDF, engineering, marketing, sales, finance, design, healthcare, supply chain and analytics. The popup opened on comparison before chat for eligible gaps. Fully supported and uncatalogued requirements left the match available without a popup.

The JD-first popup passed nine live Chrome scenarios across engineering, marketing, sales, data science, accounting, product design, healthcare operations, supply chain, and a scanned analytics resume. A sales example projected 33% to 67% because a named certification still needed evidence. Browser checks also covered keyboard dismissal, reopen, reload, the four-course limit, jobs with no relevant courses, and a 360-pixel viewport. The Sarvam run verified all three suggested questions and retained the 15% score and both shortened bullets after Apply and reload.

17 labeled Chrome scenarios passed across outbound and inbound sales, account management, revenue operations, marketing, engineering, analytics, finance, design, and operations. The cases used DOCX, text PDF, and scanned PDF. Checks covered the actual and projected scores, exact course links, the four-course limit, reload, JD switching, and layouts down to 320 px.

Automated tests cover supported alternatives, preferred skills, experience minimums, named qualifications, unknown skills, stale matches, and projected scores. Projection uses the same evidence rubric as the match and counts only displayed practice gaps. The catalogue uses direct course links and labels provider enrollment counts.
