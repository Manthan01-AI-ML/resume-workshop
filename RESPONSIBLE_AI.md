# Responsible Use of AI

## How I worked

I chose the company research, JD matching, and section enhancement workflows. I set three review criteria. Suggestions needed source evidence, edits needed an explicit Apply step, and imported fields needed to stay in their own sections.

I tried the product, reported issues with chat context, extraction, and concision, and prioritized the fixes. I used AI for design feedback, code drafts and revisions, debugging, test runs, and documentation. The walkthroughs use fictional resumes and synthesized narration.

## Example requests

These are condensed English versions of requests from my chat.

1. **Chat context** — “Test the chat with my resume and the Careerflow JD. Try short replies, a topic change, and a follow-up after pasting the JD. Take an edit from review through Apply.”
2. **Match and edit accuracy** — “Retest the same eight resume–JD pairs after the matching and claim-attribution fixes. Then use fresh pairs in a blind test and check whether any unsupported edit reaches preview.”
3. **Import and export** — “Fix the import bug that puts Technical Skills under Languages. Retest the same resume and verify that the PDF and DOCX exports each stay on one page.”

## AI in the app

LangChain coordinates the three workflows. Python handles clear requests, including known action-verb edits. The model helps route unfamiliar phrasing and draft wording. A draft is checked against the source and candidate-confirmed facts. The candidate selects what to apply. A confirmed fact affects the match when it enters a saved version. Wording edits keep the underlying evidence.

I include the chat and prompt trace through the submitted changes. The trace describes its scope and redactions.
