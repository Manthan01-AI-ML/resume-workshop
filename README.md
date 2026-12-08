# Resume workshop

Import a PDF or DOCX, chat with three resume specialists, review a source-backed edit, and apply it as a new version. The browser and HTTP tests use the same FastAPI endpoints. The editor also supports manual edits through the same Apply path.

## Run locally

Use Python 3.11+, Node.js compatible with Firebase CLI, Java 21 and a local language model. The Firestore emulator uses a demo project and runs without cloud credentials.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
npx.cmd --yes firebase-tools emulators:start --only firestore --project demo-careerflow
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

Open [the local workshop](http://127.0.0.1:8794/). The first JD match may download the small embedding model. Set `EMBEDDING_CACHE` to reuse a prewarmed cache. `LLM_BASE_URL`, `LLM_MODEL` and `LLM_API_KEY` support another OpenAI-compatible endpoint. Company research uses first-party hiring guidance for Google and OpenAI and public Greenhouse boards for other supported companies. Set `TAVILY_API_KEY` for broader search. Hiring lookups receive only company and role information.

Use this as a localhost demo with synthetic resumes. Public multi-user deployment would require authentication and per-user access checks. Browser refresh retains versions while the emulator is running. Use Firebase CLI import/export to retain emulator data across emulator restarts.

## Follow one edit through the code

1. `parsing.py` imports the resume into sections. It detects simple two-column layouts and runs local OCR only on image-heavy pages with little readable text.
2. `agents.py` runs a LangChain workflow. The router sets intent flags. The workflow fans out to Company Research and JD Matching, then passes their results to Section Enhancement. Each specialist checks whether the current turn needs it. JD Matching uses BGE embeddings, Qdrant and an explicit coverage rubric. Section Enhancement proposes one targeted edit, using a deterministic template where applicable or a structured model call for wording. The LangChain callback test verifies that the named specialist stages run and that enhancement receives the upstream evidence.
3. `app.py` gives the edit step the current draft, original evidence and explicit candidate confirmations. It stores turns and proposals in Firestore. A pending clarification stores the original request and the input it needs. A short answer can resume that request after reload. An unrelated turn clears the implicit reference to a previous draft.
4. `storage.py` applies the proposal transactionally. It checks the resume version and job revision, writes the new version and records the proposal as applied. A retry reuses the original save.
5. `resume.html` renders the source, short rationale, before/after, Apply and saved comparison. Reload reads from Firestore.

## Try one combined request

Import a synthetic resume with an Experience section and a bullet such as “Supported a FastAPI rollout by reviewing logs.” Set the company to **Stripe** and paste a short demo JD containing **FastAPI or Flask**, **Python**, and **Kubernetes** on separate lines. Send **Research Stripe and tailor my experience for this JD. Make the rollout bullet shorter and start with Reviewed.**

Open the proposal, inspect the source, then Apply and reload. To demonstrate clarification, ask to quantify impact. Answer with a specific fact you can confirm, such as ownership of the rollback plan.

To test the chat without setting form fields, send **Check job match** and paste a JD into the next message. Follow up with **What are the gaps?**. Then send **Shorten it** and answer **Experience**. After the proposal, ask **Why?** to read its rationale or **Apply it** to surface the review link. Use **Apply edit** on the preview to save it.

For the exact company sample, start with a fresh workspace and send **Optimize my resume for Google**. A bullet such as “Supported a FastAPI rollout by reviewing logs” can be rewritten to lead with the contribution already stated in the resume. Open **Company sources** and **Review proposal** to inspect the evidence and draft.

## Verify

With the emulator running and `FIRESTORE_EMULATOR_HOST` set:

```powershell
.\.venv\Scripts\python -m pip install pytest httpx
.\.venv\Scripts\python -m pytest -q
```

The tests build synthetic PDF and DOCX inputs. Tests use controlled model and research replies where exact assertions matter. See [verification](VERIFICATION.md) for live checks, timing and remaining limitations.

## Responsible use of AI

Codex generated and edited the implementation, tests, documentation and demo assets. See [Responsible use of AI](RESPONSIBLE_AI.md) for the division of work, runtime safeguards and the scope of the accompanying chat trace.
