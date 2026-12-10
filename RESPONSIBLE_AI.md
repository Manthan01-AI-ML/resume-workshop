# Responsible Use of AI

## Decisions and review

I scoped the project around three workflows: company research, JD matching, and section enhancement. My review criteria were simple. Suggestions needed source evidence, edits needed an explicit Apply step, and imported fields needed to stay in their own sections. In the browser, I flagged two issues: a short company reply lost the previous question, and my resume import mixed contact details and skills into the wrong sections.

Examples of requests I made during development:

- Test short replies, topic switches, and a pasted JD through review and Apply.
- Mark expected matches before running the app and check whether unsupported edits reach preview.
- Try scanned, rotated, and two-column resumes and verify where the extracted fields land.

## Development tools

I made the project decisions and reviewed the results. I used an AI coding assistant to discuss implementation choices, draft and revise code, debug issues, and prepare tests and documentation. The demo uses a synthetic resume and synthesized narration.

## AI in the app

LangChain coordinates the three workflows. Matching uses local embeddings and an evidence rubric. Python rules handle clear requests. For unfamiliar short messages, the configured model can select a read-only intent or ask for clarification. That classification receives the message and two context flags, while the app uses the saved resume to answer. For clear edit requests, the model can propose wording and the app checks it against the source before showing a preview. The user controls what gets saved.

The assignment requires full chat and prompt traces when AI generates code. The trace export documents its coverage and redactions. Include the trace through the final changes with the submission.
