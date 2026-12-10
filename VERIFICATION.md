# Verification

Verified locally with FastAPI, the Firestore emulator, LangChain, Qdrant, and a local Qwen model. Exact-output and failure-path tests use controlled responses where needed.

| Check | Result |
| --- | --- |
| GitHub CI | 219 tests passed for the implementation commit. [CI run](https://github.com/Manthan01-AI-ML/resume-workshop/actions/runs/48502419154) |
| Resume extraction | 347 Chrome checks passed across 12 labeled PDF and DOCX uploads and the manual edit flow. Fixtures included two-column, mixed, scanned, and rotated PDFs. |
| Import recovery | 18 of 18 browser cases passed, including locked, blank, corrupt, and oversized files. |
| Real resume | Desktop and mobile showed three jobs, two qualifications, five skill groups, and three projects in the correct sections. |
| Agent workflow | The Google prompt returned hiring guidance and a supported rewrite. A combined Stripe request exercised research, JD matching, and enhancement. |
| Save and reload | Preview showed the source line and proposed edit. Apply created Version 2, reload restored it, and version comparison showed the change. |

## Failures that shaped the design

| Failure | Fix |
| --- | --- |
| Contact links leaked into Summary. Skills landed under Projects. | Read within each PDF section and pair dates with the job on the same row. |
| “Open AI” after “Which company?” lost the research intent. | Save the pending question and use the next short reply as the company. |
| A rewrite could claim a teammate's work or introduce an unsupported metric. | Check who did the work and preserve the source qualifiers. Ask for confirmation when a missing fact matters. |
| A preview can become stale when the resume or JD changes. | Check the active resume version and job revision before Apply. Retrying the same proposal returns the existing save. |

Match scores measure evidence against a specific JD. OCR quality varies with the source. The results cover the tested inputs and local workflows. Production traffic and multilingual OCR accuracy were outside this run.

## Express learning

The latest match opens Express learning when a required gap has a relevant course. A seven-workspace Chrome run covered engineering, marketing, analytics, operations, finance, design, and support. It also checked marketing at 390 px, reload, and a JD switch that cleared the earlier suggestions.

Automated tests cover supported alternatives, preferred skills, experience minimums, named qualifications, unknown skills, stale matches, and projected scores. Projection uses the same evidence rubric as the match and counts only displayed practice gaps. The catalogue uses direct course links and labels provider enrollment counts.
