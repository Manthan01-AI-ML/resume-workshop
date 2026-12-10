# Resume Workshop

Compare a PDF or Word resume with a job description, ask what supports the match, and review suggested edits before saving. The built-in sample takes you through the full workflow without uploading a personal resume.

**Bonus feature · Express Learning**

*A killer feature I built for Careerflow, with love.*

The match screen pairs specific skill gaps with courses and practice tasks. **This is my strongest revenue idea for Resume Workshop.** An approved affiliate integration could earn a commission on eligible course purchases. [See how it works](#express-learning)

**Try it after [starting locally](#run-locally)**

1. Choose **Try sample resume** and click **Compare resume** with the prefilled job description.
2. The popup opens before chat. Check for **67% current coverage**, a **Kubernetes** gap, and **100% potential coverage** if you can show evidence of that skill.
3. Open **Practice task** to see the deployment exercise, or choose **View course on Coursera** to see the course listing.

## Run locally

You need Git, Python 3.12, Node.js 24, and Java 21. Start in the directory where you want the clone.

**Terminal 1 — Install dependencies and start Firestore**

```powershell
git clone https://github.com/Manthan01-AI-ML/resume-workshop.git
cd resume-workshop
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
npx.cmd --yes firebase-tools@15.38.1 emulators:start --only firestore --project demo-careerflow
```

Keep the emulator running on port `8793`. Open Terminal 2 in the cloned `resume-workshop` directory. On macOS or Linux, use `python3.12` to create the virtual environment, `.venv/bin/python` to run Python, and `npx` in place of `npx.cmd`.

**Terminal 2 — Start the workshop**

```powershell
$env:FIRESTORE_EMULATOR_HOST = '127.0.0.1:8793'
$env:GOOGLE_CLOUD_PROJECT = 'demo-careerflow'
.\.venv\Scripts\python -m uvicorn app:create_app --factory --host 127.0.0.1 --port 8794
```

For macOS or Linux, use `export FIRESTORE_EMULATOR_HOST=127.0.0.1:8793`, `export GOOGLE_CLOUD_PROJECT=demo-careerflow`, and run the same Uvicorn command with `.venv/bin/python`.

Open [localhost:8794](http://127.0.0.1:8794/) and choose **Try sample resume**. The first comparison downloads and caches the BGE embedding model. If the download is unavailable, the match panel shows that it used exact evidence only.

### Enable model-assisted chat

The workshop can import documents, score a match, and handle common edits without a chat model. For unfamiliar wording and model-assisted drafts, start [llama.cpp](https://github.com/ggml-org/llama.cpp/releases) with [Qwen2.5 1.5B Instruct Q4_K_M](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF) in a third terminal. Adjust the binary and model paths for your machine.

```powershell
& 'C:\path\to\llama-server.exe' --model 'C:\path\to\qwen2.5-1.5b-instruct-q4_k_m.gguf' --alias resume-local --host 127.0.0.1 --port 8795 --ctx-size 4096 --parallel 1 --no-ui
```

| Setting | Local default or purpose |
| --- | --- |
| `LLM_BASE_URL` | `http://127.0.0.1:8795/v1` |
| `LLM_MODEL` | `resume-local`, the alias in the command above |
| `LLM_API_KEY` | `local` for llama.cpp. Set this to the credential expected by your endpoint if you change providers. |
| `EMBEDDING_CACHE` | Optional directory for the BGE cache |
| `TAVILY_API_KEY` | Optional source discovery for employer research |

## Try the sample

1. Choose **Compare resume** with the prefilled posting. The sample shows **67% evidence coverage**. The resume supports FastAPI and Python. Kubernetes is missing, so Express Learning offers a course and a deployment exercise.
2. Close the popup and choose **Continue to chat**. Ask **What did I do with FastAPI?** to get the saved contribution and a link to its version. Try **Am I in the running?** with local chat enabled for a short fit assessment.
3. Ask **Make the first Experience bullet more concise. Start with Reviewed.** Select **Review proposal**, read the source and before/after, and click **Apply edit**.
4. Reload and open Experience. The same edit is in **Version 2**. The evidence is unchanged, so coverage stays at 67%. **Download** exports the selected version as DOCX or PDF.
5. To exercise all three specialists, set Google as the target company and ask **Research Google and tailor my experience to this JD. Start the rollout bullet with Reviewed.** Open **Run details** to see the stages that ran.

For your own resume, upload a PDF or DOCX and paste the posting in **Add a job description**. Open chat without a posting if you only want to work on wording. Scanned pages use English OCR. Check the import receipt before editing.

Exports use the workshop's editable layout. Single-page PDF uploads can use a more compact layout when the saved text fits on one page. Longer content flows across pages.

## How it works

| Part | Implementation |
| --- | --- |
| Browser and requests | [`app.py`](app.py) serves the Jinja interface in [`resume.html`](resume.html). A browser session owns each workspace. |
| Document import | [`parsing.py`](parsing.py) reads PDF text and DOCX paragraphs and tables, and runs OCR where needed. [`resume_structure.py`](resume_structure.py) organizes editable sections. |
| Conversation | [`agents.py`](agents.py) uses LangChain to coordinate company research, JD matching, and section enhancement. Clear requests use rules. Unfamiliar requests can use the local model to route or draft. |
| Evidence | [`job_requirements.py`](job_requirements.py) parses qualifications. BGE embeddings and an in-memory Qdrant index help find related resume lines. Employer lookup receives the company and role. The rewrite step gets the relevant source lines and candidate confirmations. |
| Save and export | [`storage.py`](storage.py) stores turns, previews, evidence, and immutable versions in Firestore. Apply checks the resume version and JD revision before committing. [`resume_export.py`](resume_export.py) exports the selected version in a consistent single-column layout. |

### Match score

The score is the percentage of required qualifications supported by saved evidence. Each requirement earns 1 for direct support, 0.5 for partial support, or 0 when no evidence is found. Preferred qualifications are excluded. For two supported requirements and one gap, coverage is `(1 + 1 + 0) / 3 = 67%`.

An **and** group requires evidence for each item. An **or** group needs one complete alternative. A quantity such as “at least 3 years of nursing experience” needs evidence of the amount and the work it describes. Wording edits preserve the earlier evidence. Candidate-confirmed facts enter the score when they are applied to the resume. Correcting the source refreshes the evidence for that section.

### Express Learning

A match gap should give the candidate a next step. [`learning.py`](learning.py) pairs trainable gaps with relevant courses and practice tasks. For example, the Kubernetes suggestion includes a small deployment exercise. A certification can stay outstanding even when there is a course for another requirement.

Course links open the provider listing. [Coursera affiliate program](https://www.coursera.org/about/affiliates)

## Verify

With the emulator running and the environment variables above set, run:

```powershell
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python -m pytest -q
```

See [Verification](VERIFICATION.md) for the review checklist, local checks, and scope.
