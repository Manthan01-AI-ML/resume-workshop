# Career Flow Resume Workshop

Upload a resume, compare it with a job description, and review suggested changes. Apply the edits you want and download that saved version as an editable DOCX or a text PDF.

## Run locally

Install Git, Python 3.12, Node.js 24 and Java 21. For model-assisted chat, download [llama.cpp](https://github.com/ggml-org/llama.cpp/releases) and [Qwen2.5 1.5B Instruct Q4_K_M](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF). Match scoring and known wording edits also run without the chat model.

**Terminal 1 · Install and start Firestore**

```powershell
git clone https://github.com/Manthan01-AI-ML/resume-workshop.git
cd resume-workshop
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
npx.cmd --yes firebase-tools@15.38.1 emulators:start --only firestore --project demo-careerflow
```

**Terminal 2 · Start the model**

```powershell
& 'C:\path\to\llama-server.exe' --model 'C:\path\to\qwen2.5-1.5b-instruct-q4_k_m.gguf' --alias resume-local --host 127.0.0.1 --port 8795 --ctx-size 4096 --parallel 1 --no-ui
```

**Terminal 3 · Start the app from `resume-workshop`**

```powershell
$env:FIRESTORE_EMULATOR_HOST = '127.0.0.1:8793'
$env:GOOGLE_CLOUD_PROJECT = 'demo-careerflow'
.\.venv\Scripts\python -m uvicorn app:create_app --factory --host 127.0.0.1 --port 8794
```

Open [the local workshop](http://127.0.0.1:8794/). On macOS or Linux, use `python3.12` for the virtual environment, `.venv/bin/python` for Python commands, `npx` for Firebase, and `export NAME=value` for environment variables. Use the `llama-server` binary for your OS. The first JD match downloads the BGE embedding model and caches it.

| Environment variable | Local value or default |
| --- | --- |
| `FIRESTORE_EMULATOR_HOST` | `127.0.0.1:8793` for the local emulator |
| `GOOGLE_CLOUD_PROJECT` | `demo-careerflow` for the local walkthrough |
| `LLM_BASE_URL` | `http://127.0.0.1:8795/v1` by default |
| `LLM_MODEL`, `LLM_API_KEY` | `resume-local` and `local` by default. Use the alias and key expected by your endpoint. |
| `EMBEDDING_CACHE` | Optional path to reuse a BGE model cache |
| `TAVILY_API_KEY` | Optional key for broader company research |

## Try the workflow

1. Choose **Try sample resume** or upload a PDF or DOCX. Check the import receipt for pages read with OCR.
2. Paste a JD and click **Compare resume**. The sample shows FastAPI and Python evidence with a Kubernetes gap. If a course fits, Express Learning opens over the match result. Close it and click **Continue to chat**.
3. Choose **Strengthen action verbs**, request a shorter bullet, or ask **Optimize my resume for Google**. For a company-only or wording request, use **Open resume chat without a job description**. To try all three agents together, set the company to Google and ask **Research Google and tailor my experience to this JD. Start the rollout bullet with Reviewed.**
4. Open **Review proposal**, check the original evidence, and select the changes you want. Click **Apply edit**. Reload to see the saved version, then use **Download** to get an editable DOCX or a PDF. Both use the same single-column layout and the selected saved version.

## Architecture

| Code | Responsibility |
| --- | --- |
| [`app.py`](app.py) + [`resume.html`](resume.html) | FastAPI routes and server-rendered UI. Owns the upload, JD, chat, preview and download flow. A browser session owns each workspace. |
| [`parsing.py`](parsing.py) + [`resume_structure.py`](resume_structure.py) | Read PDF text and DOCX paragraphs and tables. Run local English OCR on pages that need it. Organize the source into editable sections. |
| [`agents.py`](agents.py) | LangChain routes clear requests with Python rules and asks the model for intent when phrasing is ambiguous. Company Research and JD Matching feed Section Enhancement. Google Careers and public job boards supply company context. |
| [`job_requirements.py`](job_requirements.py) | Extract and deduplicate qualifications. Resolve grouped skill requirements against literal evidence. |
| [`storage.py`](storage.py) | Firestore stores the job context, turns, proposals and immutable saved versions. Apply checks the base version and job revision before saving the selected edits. |
| [`learning.py`](learning.py) + [`resume_export.py`](resume_export.py) | Curated course lookup from match evidence. Generate DOCX and PDF from the saved section text. |

Company lookup receives the company and role. The rewrite step receives the relevant source, candidate-confirmed facts and matching requirements. Common changes such as leading with an existing contribution use Python.

## How the match score works

1. Parse and deduplicate up to 18 qualifications, prioritizing required ones. Headings, bullets, and phrases such as “must have” identify requirements. In a short posting such as “Support Engineer” followed by “Python is required” and “Kubernetes is required,” only those two qualifications count. Preferred qualifications stay outside the score.
2. Assign one point for direct support, half a point for partial evidence, and zero for a gap. Local BGE embeddings and Qdrant surface related lines for partial evidence. An **and** requires each part. An **or** requires one complete alternative. Both `(Python and SQL) or (Java and Go)` and `either Python and SQL or Java and Go` count as one qualification. Python and Go alone earn partial credit.
3. Divide the points by the number of required qualifications and multiply by 100. If three requirements are supported, partial and missing respectively, coverage is `(1 + 0.5 + 0) / 3 × 100 = 50%`.

Each saved version keeps its display text and the evidence used for matching. A correction saved through **Edit extracted text** updates that section’s evidence and refreshes the score. Generated wording keeps the underlying evidence. This score measures evidence for the selected posting.

## Grounded chat

Ask **What did I do with FastAPI?** The answer quotes saved resume lines and links to the section in the version it read. Exact terms and known aliases give direct citations. When there is no direct hit, BGE and Qdrant can retrieve related contributions with a shared topic and evidence for named tools. The answer labels these as related. If neither path finds support, it asks for a project or section to check.

**Why would they select me?** leads with a relevant, supported contribution and prefers measured outcomes over skill lists. It also points out a remaining qualification gap when one exists.

The local Qwen model helps classify unfamiliar requests and draft wording. Drafts go through factual checks and an explicit preview. The test suite checks source citations, cases with missing evidence, scope boundaries, and edits that must preserve a candidate’s claims.

## Express Learning

I added Express Learning so a candidate has a next step when the match shows a gap. The popup pairs specific, trainable gaps with courses and a practice task. The catalogue includes topics from sales, marketing, HR, education, customer support, design, IT, accounting and healthcare. Its projection shows the coverage the candidate could reach by demonstrating those skills. Gaps without a course stay visible under **Requirement evidence**.

An approved [Coursera affiliate integration](https://www.coursera.org/about/affiliates) could turn relevant referrals into commission on eligible purchases. **View course on Coursera** opens the provider listing. Course cards show rounded enrollment figures when Coursera reports them.

## Verification and AI use

With Firestore running and `FIRESTORE_EMULATOR_HOST` set:

```powershell
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python -m pytest -q
```

[Verification](VERIFICATION.md) records the tested workflows and limits. [Responsible Use of AI](RESPONSIBLE_AI.md) describes my use of assistance and how the app handles model output. The private submission bundle records the commit used for the demo, CI and chat trace.
