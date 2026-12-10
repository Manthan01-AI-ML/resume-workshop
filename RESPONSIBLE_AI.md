# Responsible Use of AI

## Where I used AI

I chose the company research, JD matching, and section enhancement workflows. I set three review criteria. Suggestions needed source evidence, edits needed an explicit Apply step, and imported fields needed to stay in their own sections.

I used AI assistance for design feedback, implementation drafts and revisions, debugging, tests, and documentation. I tried the product, reported failures in chat context, extraction and concision, and set the priorities for each revision. The demo uses fictional resumes and synthesized narration.

## AI in the app

LangChain coordinates the three workflows. Python handles clear requests, including known action-verb edits. The model helps route unfamiliar phrasing and draft wording. A draft goes through checks against the source and candidate-confirmed facts. The candidate selects what to apply. Confirmed source corrections can change the match score. Generated wording keeps the underlying evidence.

I include the chat and prompt trace through the submitted changes. The trace describes its scope and redactions.
