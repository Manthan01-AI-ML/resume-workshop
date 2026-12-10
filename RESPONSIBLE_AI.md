# Responsible Use of AI

## Where I used AI

I chose the company research, JD matching, and section enhancement workflows. I set three review criteria. Suggestions needed source evidence, edits needed an explicit Apply step, and imported fields needed to stay in their own sections.

I used an AI coding assistant to discuss the design, draft and revise code, debug issues, and prepare test cases and documentation. My feedback included a short company reply losing its context, contact details leaking into the summary, and a concise edit that barely changed the text. The recorded demo uses fictional resumes and synthesized narration.

## AI in the app

LangChain coordinates the three workflows. Python handles clear requests, including known action-verb edits. The model helps route unfamiliar phrasing and draft wording. A draft goes through checks against the source and candidate-confirmed facts. The candidate reviews the proposed text and selects what to apply.

I include the chat and prompt trace through the submitted changes. The trace describes its scope and redactions.
