# Signing Lab & Development

A local-first sign language learning and development toolkit. It runs entirely on your machine and can be customized or replaced with your own frontend. This repo contains:

- **Learner mode**: camera practice, tutorial video, and live LLM feedback.
- **Developer mode**: upload & label videos, predict on uploads, extract landmarks, create model versions.

## Quick Start (Users)

1. Install Python deps

```bash
uv pip install -r requirements.txt
```

2. Start Postgres (optional but recommended for developer mode)

```bash
docker compose up -d
```

3. Start the app

```bash
uv run uvicorn backend.app:app --reload --reload-dir backend --reload-dir frontend
```

4. Open in your browser:

```
http://127.0.0.1:8000
```

## Quick Start (Developers)

You can build your own frontend using the backend API. See `backend/README.md` for the full API contract, request/response formats, and error behavior.

Highlights:
- `GET /api/signs` – list all signs + tutorial metadata
- `POST /api/predict` – send a frame, get predictions + landmarks
- `POST /api/feedback` – get LLM coaching (local Ollama)
- `POST /api/dev/upload` – upload labeled video
- `POST /api/dev/predict_video` – predict label on uploaded video
- `POST /api/dev/extract_landmarks` – extract landmarks from video
- `GET /api/models` + `POST /api/models/select` – manage model versions

## How To Use (Learner Mode)

- Hold the sign for about 5–10 seconds for accurate recognition.
- The app confirms a sign only when it matches the target sign.
- If you are doing a different sign, it tells you what it thinks you are doing and can provide LLM feedback.
- Live LLM feedback can be triggered manually or on sign change (configurable in settings).

## How To Use (Developer Mode)

Developer mode is for collecting data, testing predictions, and training new weights.

Recommended workflow:
1. Upload a video and label it in Developer mode.
2. Click **Extract landmarks** (stores `.npz` files locally).
3. Click **Train** (creates a new weights file + model version).
4. Select the new model version for Learner or Developer mode.

## LLM (Local Only)

This project uses **Ollama** for local LLM feedback. You can change the model and URL in the UI settings.

Setup:

```bash
./scripts/setup-ollama.sh
```

Default model: `qwen2.5:3b`.

## Custom Frontends

The backend is UI-agnostic. You can swap the frontend by:

- Calling `/api/signs` to populate the sign menu
- Sending camera frames to `/api/predict`
- Triggering `/api/feedback` on sign changes or user request

## Configuration

Environment variables:

- `DATABASE_URL` – Postgres connection string
- `OLLAMA_BASE_URL` – LLM endpoint (default: `http://localhost:11434`)
- `OLLAMA_MODEL` – default model (default: `qwen2.5:3b`)

## Project Layout

```
backend/   FastAPI server + model runtime
frontend/  HTML/CSS/JS single-page UI
vendor/    Original sign-language model and assets
scripts/   Local helpers (Ollama setup)
db/        Postgres schema
```

## Portability Notes

- The app runs fully locally and can be hosted behind a reverse proxy later.
- The LLM is local and optional. If Ollama is not running, feedback is gracefully disabled.
- Postgres is optional for basic usage, but required for developer mode uploads and versioning.

## Licenses & Credits

See `THIRD_PARTY_NOTICES.md` for third-party licenses and attribution.

This repository is released under the MIT License. See `LICENSE`.

Credit note: the original model code + weights come from the open-source sign-language repo (MIT License).
