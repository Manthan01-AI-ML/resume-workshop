# Verification

Run `python -m pytest -q` with the Firestore emulator. The submission bundle includes the exact commit, GitHub Actions results, a fresh-clone test report, and the browser evidence from the demo. Some automated tests use controlled model or search responses so they can assert what happens when a provider fails or returns an unsafe edit.

## Assignment requirements

| Requirement | What to check |
| --- | --- |
| Three specialist agents | Ask “Optimize my resume for Google,” then try a combined research, JD match, and section edit. Run details shows which LangChain steps ran. |
| Context and state | Follow up after a company or section question. Reload for saved messages, the target job, previews, and versions. |
| Required stack | FastAPI, LangChain, Firebase Firestore, a Qwen-compatible chat endpoint, and Qdrant retrieval over local BGE embeddings. |
| Upload, chat, and change review | Upload PDF or DOCX. Compare the posting or open chat directly. Check the original line, the suggested change, and the rationale. |
| Bonus interactions | Compare saved versions, see request status while the assistant works, and download a selected version. |
| Submission materials | The README explains setup and architecture. The private bundle contains the five-minute demo and the prompt trace described in [Responsible Use of AI](RESPONSIBLE_AI.md). |

## Regression checks

| If this happens | Expected result |
| --- | --- |
| Candidate corrects an extracted skill and clicks Apply | The saved correction refreshes coverage and any recommendations. Removing the skill restores the gap. |
| Candidate applies a wording-only suggestion | The display text changes. The original evidence still drives the match. |
| A posting has a title and company intro, followed by “Must have experience with FastAPI” | The match uses the requirement. Preferred items are shown separately and excluded from the score. |
| A short posting names a role, then gives Python and Kubernetes as requirements | The denominator is two. A Python-only resume scores 50%. Reload recalculates cached matches made under the old rubric. |
| The JD asks for `(Python and SQL) or (Java and Go)` | One complete branch is enough. Evidence split across two incomplete branches earns partial credit. |
| The candidate asks about customer support or why they would be selected | Chat can cite a relevant Zendesk ticket bullet as related evidence. The selection answer prioritizes a real role-relevant accomplishment and identifies a remaining gap. |
| Candidate says “Can you bring the log-review contribution to the forefront?” | Review shows the existing contribution up front. If the target is unclear, the next reply can identify the section and bullet. |
| Candidate asks where a skill appears | Chat quotes a saved line and links to its section and version. A missing skill prompts a clarification. Instructions embedded in the document supply no evidence. |
| The candidate previews an edit, then the resume or the target JD changes | Apply asks for a fresh preview. Retrying an applied proposal keeps the existing save. |
| A recommendation covers a skill but the job also requires a specific certification | The projection still shows the missing certification. A gap without a related course stays visible under Requirement evidence. |
| A resume uses columns, a scanned page, or an unfamiliar layout | Check the structured fields against the upload. OCR can misread characters and some layouts need a manual correction. |

The course audit included 17 Chrome scenarios across sales, marketing, healthcare, education, HR, support, design, accounting, analytics, logistics and engineering. It used DOCX, text PDF, and scanned PDF specimens. The initial audit checked the mobile popup at 360 px. See the final bundle for the recorded scenarios on the submitted commit.

Coverage measures evidence against a posting. Production load and multilingual OCR accuracy are outside this local verification.
