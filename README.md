# Resume Workshop — Career Flow Assignment

Import a PDF or DOCX, chat with three resume specialists, review a source-backed edit, and apply it as a new version. The browser and HTTP tests use the same FastAPI endpoints. The editor also supports manual edits through the same Apply path.

## Run locally

Use Python 3.12, Node.js 24, Java 21 and a local language model. The Firestore emulator uses a demo project and runs without cloud credentials.

```powershell
git clone https://github.com/Manthan01-AI-ML/resume-workshop.git
cd resume-workshop
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
npx.cmd --yes firebase-tools@15.38.1 emulators:start --only firestore --project demo-careerflow
```

In a second terminal, start [llama.cpp](https://github.com/ggml-org/llama.cpp/releases) with [Qwen2.5 1.5B Instruct Q4_K_M](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF). Replace the two paths with your downloaded executable and model:

```powershell
& 'C:\path\to\llama-server.exe' --model 'C:\path\to\qwen2.5-1.5b-instruct-q4_k_m.gguf' --alias resume-local --host 127.0.0.1 --port 8795 --ctx-size 4096 --parallel 1 --no-ui
```

In a third terminal in this directory:

```powershell
$env:FIRESTORE_EMULATOR_HOST = '127.0.0.1:8793'
$env:GOOGLE_CLOUD_PROJECT = 'demo-careerflow'
.\.venv\Scripts\python -m uvicorn app:create_app --factory --host 127.0.0.1 --port 8794
```

Open [the local workshop](http://127.0.0.1:8794/). The first JD match may download the small embedding model. Set `EMBEDDING_CACHE` to reuse a prewarmed cache. `LLM_BASE_URL`, `LLM_MODEL` and `LLM_API_KEY` support another OpenAI-compatible endpoint with JSON Schema output. Company research uses first-party hiring guidance and public Greenhouse, Lever and Ashby job boards. Set `TAVILY_API_KEY` for broader web discovery. Hiring lookups receive company and role information. If research cannot find a source, paste the posting in chat to continue. Changing the employer clears an unchanged JD from the previous employer.

## First-run walkthrough

1. Click **Try sample resume** to open a fictional backend resume with a JD already filled in.
2. Click **Compare resume**. Open **Requirement evidence** to see two supported requirements and Kubernetes as the gap.
3. Click **Continue to chat**. Tap a suggested question to send it, or type **Make the first experience bullet more concise. Start with Reviewed.** Open **Review proposal**, inspect the changed line, then click **Apply edit**. Reload and compare with version 1.

Use **New resume** to test PDF or DOCX upload separately. The sections panel shows experience by role, employer and stated dates, followed by duties. Education shows the qualification and institution. Skills stay grouped under any categories supplied by the resume. Use **Edit extracted text** to make a correction, preview it, then apply it as a new version. If a line is ambiguous, the panel preserves it for review.

Try a scanned PDF to see the import receipt. The included English OCR recognizer runs locally after dependency installation. It lists the extracted sections, any pages read with OCR, and pages to review. The importer keeps selectable text in a mixed PDF and checks OCR duplicates against individual text lines. Blank separator pages are skipped and reported. If a nonblank page cannot be read at all, the upload explains which page to fix. Review OCR text, especially names and numbers, before using it to match or edit a resume.

Each app process has one PDF reader thread. It handles the full PDF lifecycle and admits one active import plus one waiting import. Further uploads receive a retry message. DOCX uploads proceed independently.

Share the GitHub repository for reviewers to clone and run locally with synthetic resumes. Each workspace belongs to the browser session that imported it. Reloads in that session keep the workspace available while the emulator is running. Earlier workspaces and browsers without the original cookie need a fresh import. Use Firebase CLI import/export to retain emulator data across emulator restarts. A hosted multi-user beta requires accounts, abuse controls, and a retention policy.

## Bonus · Express learning

When a comparison finds a required skill covered by the catalogue, **Express Learning** opens with the current and potential evidence scores. Close it to continue, or reopen it from **Explore skill gaps**. Try Kubernetes, GA4, Salesforce CRM, Power BI, medical terminology, or supply chain logistics in different postings. Each course links to a provider and includes a practice task. The projection assumes the candidate can show evidence of the displayed skills. Other requirements are counted separately.

[learning.py](learning.py) maps required, missing skills to a curated catalogue. It uses the current match and leaves experience minimums and named qualifications in the evidence report. Enrollment figures are rounded from provider listings where shown. Course pricing and enrollment details are on Coursera.

**Business opportunity** · An approved [Coursera affiliate integration](https://www.coursera.org/about/affiliates) could earn commission on eligible purchases, with a clear disclosure next to each participating link. The demo uses direct course links. Relevance to the JD determines recommendations.

## Follow one edit through the code

1. `parsing.py` imports the resume into sections. It detects simple two-column layouts and uses local OCR for scanned pages, significant image regions and sparse pages with outlined text. The receipt reports where OCR contributed text.
2. `agents.py` runs a LangChain workflow. Python rules route clear requests. For unfamiliar short messages, the configured LLM can choose a supported conversational intent or ask for clarification. The fallback gets the message and whether a JD or preview is available. It cannot authorize an edit. Company Research and JD Matching pass their results to Section Enhancement. JD Matching uses BGE embeddings, Qdrant and a fixed rubric. Section Enhancement uses known wording changes or a structured model call. The LangChain callback test verifies that enhancement receives the upstream evidence.
3. `app.py` gives the edit step the current draft, original evidence and explicit candidate confirmations. It stores turns and proposals in Firestore. A pending clarification stores the original request and the input it needs. A short answer can resume that request after reload. An unrelated turn clears the implicit reference to a previous draft.
4. `storage.py` saves a chat turn, its job context and its proposal together after checking the starting version. Apply writes the new version, the active version and the saved proposal in one Firestore batch guarded by the resume's update time. Repeating Apply on the same proposal reuses the original save.
5. `resume.html` renders the source, short rationale, before/after, Apply and saved comparison. Reload reads from Firestore.

## Try one combined request

Import a synthetic resume with an Experience section and a bullet such as “Supported a FastAPI rollout by reviewing logs.” Set the company to **Stripe**, paste a short demo JD containing **FastAPI or Flask**, **Python**, and **Kubernetes** on separate lines, then click **Compare resume**. In chat, send **Research Stripe and tailor my experience for this JD. Make the rollout bullet shorter and start with Reviewed.**

Open the proposal, inspect the source, then Apply and reload. To demonstrate clarification, ask to quantify impact. Answer with a specific fact you can confirm, such as ownership of the rollback plan.

Tap **What are the gaps?** after comparing. Then send **Shorten it** and answer **Experience**. After the proposal, ask **Why?** to read its rationale or **Apply it** to surface the review link. Use **Apply edit** on the preview to save it.

To test the assignment's Experience prompt, compare a posting that requires FastAPI, then send **Update my experience section to better match this job description**. With the example rollout bullet, the app previews an update that leads with the candidate's log review.

For the exact company sample, compare the sample JD first, then send **Optimize my resume for Google**. A bullet such as “Supported a FastAPI rollout by reviewing logs” can be rewritten to lead with the contribution already stated in the resume. Open **Company sources** and **Review proposal** to inspect the evidence and draft.

## Verify

With the emulator running and `FIRESTORE_EMULATOR_HOST` set:

```powershell
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python -m pytest -q
```

GitHub Actions runs this suite against a fresh Firestore emulator on pushes and pull requests. The tests build synthetic PDF and DOCX inputs and use controlled model and research replies where exact assertions matter. See [verification](VERIFICATION.md) for browser checks and remaining limitations.

## Responsible use of AI

See [Responsible use of AI](RESPONSIBLE_AI.md) for development assistance, runtime safeguards, and the scope of the accompanying chat trace.
