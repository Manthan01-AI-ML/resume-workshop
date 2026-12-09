# Responsible use of AI

## How the project was produced

This is an AI-assisted implementation. OpenAI Codex generated and revised the project code, tests, documentation, synthetic fixtures, regression scripts, and demo materials. Its work included reading the brief, implementing the upload and resume-edit flow, debugging chat context, adding the LangChain orchestration, and running the verification commands. The candidate used the chat to set scope and priorities, request a compact implementation they could explain, try the interface, and report a broken company-research follow-up. The candidate authorized AI-written code during the project. The submission does not claim independent human authorship of the generated code.

The supplied five-minute walkthrough uses recorded localhost interactions on a synthetic resume, an AI-written script, and synthesized narration. The narrated voice is computer-generated.

## How AI is used in the application

- A LangChain workflow routes each turn and coordinates company research, JD matching, and section enhancement. Company research uses public hiring guidance and job boards, with optional Tavily discovery. Research receives company and role information, while resume evidence stays with the configured rewrite model.
- JD matching uses local BGE embeddings and Qdrant retrieval. The application computes evidence coverage from a fixed rubric. Coverage describes evidence in the uploaded resume for that posting.
- The default rewrite model is Qwen2.5 served through a local OpenAI-compatible endpoint. Some supported edits use deterministic code, such as leading with an existing contribution or reordering existing data-science skills.
- The application delimits resume, JD, and source text as data. Structured validation and proposal checks reject tested examples of unsupported metrics and technology names, changes in currency or sign, multi-line scope expansion, and instruction echo. These checks have bounded coverage and the candidate reviews the result before use.
- The model proposes wording. FastAPI renders the original evidence, the changed line, and a short rationale. A guarded Firestore batch writes a version only when the candidate clicks **Apply edit** and the proposal's base and job revision still match.

## Verification and trace

The verification notes distinguish controlled test doubles from local live runs. The local Firestore emulator, localhost browser, and local model were used for the demonstrated workflow. The browser recordings do not show a real candidate resume. Arbitrary import layouts, production traffic, and exhaustive factual verification remain outside the verified scope.

The accompanying trace contains the assignment chat's user-visible text history and a separate record of tool inputs, including code-generation and editing calls. It identifies the redactions and exclusions at the beginning. The raw runtime export, hidden instructions, private reasoning, tool results and attachment binaries are outside that submitted trace.
