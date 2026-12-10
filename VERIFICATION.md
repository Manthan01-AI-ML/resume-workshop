# Verification

Run `python -m pytest -q` with the Firestore emulator running. The public [CI workflow](.github/workflows/ci.yml) installs the project dependencies and starts its own emulator. The final submission includes the run URL, test reports, and browser results for the submitted commit.

## Reviewer walkthrough

| Check | What to look for |
| --- | --- |
| Import and organize | Upload a text PDF, scanned PDF, or DOCX. Confirm the extracted sections and check pages marked for OCR review. |
| Match a posting | Paste a JD and inspect its required and preferred qualifications. Open each requirement to see the evidence behind the result. |
| Chat and follow up | Ask about the work described in the resume, then about fit for the same role. If details are missing, the reply asks for the specific section or fact needed. |
| Coordinate the three specialists | Ask “Optimize my resume for Google,” then combine company research, JD matching, and a section edit. Inspect the sources, run details, and proposed change. |
| Review and save | Read the before/after and source. Apply selected changes, reload, compare versions, then open a DOCX and PDF export of the saved version. |
| Explore skill gaps | Check a gap with a course and a practice task. In the sales example the separate certification remains outstanding. |

## Release regressions

| Case | Expected behavior |
| --- | --- |
| Ask what you did with a technology that only appears under Skills | The reply distinguishes the listing from a specific contribution. An actual work example is quoted and linked to its saved version. |
| Ask what you did at a named employer, then ask “And at [another employer]?” | Each reply cites the duties from the corresponding saved entry. |
| Tailor for “this job description” with an employer already saved | The job and employer remain in place. Naming a new employer switches the target. |
| Give a measured outcome after the chat asks for impact | The exact value appears in the preview when it is supported by the confirmation. |
| Confirm a new skill, then apply or remove it | A draft leaves the score unchanged. The applied fact survives later chat and reload. Removing it from the source restores the gap. |
| Rephrase a bullet without adding evidence | The saved display text changes and the score stays the same. |
| Compare unrelated tenure, an upper bound, or a learning goal | An unrelated role and a future goal earn no direct credit. An upper bound provides partial support only when the activity matches. |
| Compare grouped requirements or a posting with no headings | One complete alternative satisfies an or group. The position title and preferred qualifications stay outside the score. |
| Compare with no embedding cache and no network access | The score uses exact evidence and the match panel shows the fallback notice. |
| Name a bullet in a multi-step chat request | The proposal edits the named bullet. If more than one bullet matches, replying with its number continues the edit. |
| Request an edit to the last bullet across several roles | The preview targets the last bullet and keeps each contribution under its employer. |
| Compare a posting with two alternative skills in the course catalogue | Express Learning can show one course for a complete alternative. Both options stay visible in the requirement. |
| Change the target or resume with a preview open | Apply asks for a fresh preview. Retrying an applied proposal keeps the saved version. |
| Upload a PDF with a programming-language row inside Technical Skills | The row stays in Technical Skills. A separate spoken Languages section keeps its own heading. |
| Upload a PDF with consecutive employers or a date and location on one line | Each role keeps its own employer, dates, location, and bullets. A separate Key Achievements heading keeps its own section. |
| Import a skills table with a wrapped value | The wrapped items stay under their original skill category. |
| Import a two-column resume header with contact details above the name in the right column | The name leads the structured view and exports. The contact details remain in the resume. |
| Upload a DOCX with its name and email in a first-page header table | The contact details appear in the workspace and in both saved export formats. |
| Search an exported PDF for an email with the letters fi or ff | The exact address stays searchable. Importing a PDF with those Latin ligatures expands them to separate letters. |
| Download a dense one-page PDF upload after an edit | A compact layout retains all saved text on one page when it fits. Content that needs more space continues on later pages. |

Tests use controlled provider replies for cases such as timeouts and rejected drafts. The browser walkthrough separately exercises a local chat model, the Firestore emulator, live company guidance, and the exported documents. It uses fictional resumes.

Local verification covers representative formats and roles. Production load, multilingual OCR accuracy, and arbitrary resume layouts remain outside that scope.
