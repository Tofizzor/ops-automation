# Internal Ops Automation Platform — POC

Minimal proof of concept: a React UI sends a script path and arguments to a FastAPI backend, which runs the script locally and returns stdout, stderr, and exit code.

**Warning:** This POC has no authentication and will execute any file path the user provides on the machine running the backend. Use only on trusted local/dev hosts.

## Prerequisites

- Python 3.11+
- Node.js 18+

## Quick start

### 1. Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python run.py
```

API: http://127.0.0.1:8000 — docs at http://127.0.0.1:8000/docs

### 2. Frontend

```powershell
cd frontend
npm install
npm run dev
```

UI: http://localhost:5173 (proxies `/api` to the backend)

### 3. Try a sample script

Use an absolute path, for example:

| Field | Value |
|-------|--------|
| Script path | `C:\Users\Justas\Projects\Internal Ops Automation Platform\samples\hello.ps1` |
| Arguments | `-Name Alice` |

Or for Python:

| Script path | `...\samples\hello.py` |
| Arguments | `Bob` |

## API

`POST /api/execute`

```json
{
  "script_path": "C:\\path\\to\\script.ps1",
  "arguments": "-Name Alice"
}
```

`arguments` may also be a JSON array: `["-Name", "Alice"]`.

Supported extensions: `.py`, `.ps1`, `.bat`, `.cmd`, `.sh`, `.pl`, or run directly if executable.

## Project layout

```
backend/          FastAPI app
frontend/         Vite + React UI
samples/          Example scripts
docs/             Planning documents
```
