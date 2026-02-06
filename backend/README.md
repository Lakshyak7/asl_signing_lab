# Backend API (Signing Tutorial)

This backend exposes a minimal HTTP API so you can build any custom frontend.

## Run

```bash
uv run uvicorn backend.app:app --reload --reload-dir backend --reload-dir frontend
```

## Endpoints

### `GET /api/signs`
Returns the list of available signs and tutorial metadata.

**Response**
```json
[
  {
    "name": "hello",
    "tutorial": {
      "title": "ASL Sign for Hello",
      "url": "https://www.signasl.org/sign/hello",
      "summary": "Auto-linked dictionary page for this sign.",
      "source": "SignASL"
    }
  }
]
```

### `POST /api/predict`
Send a single frame and get the model prediction. The backend returns landmarks to enable overlays and coaching.

**Request**
```json
{
  "image": "data:image/jpeg;base64,...",
  "target": "hello"
}
```

**Response**
```json
{
  "sign": "hello",
  "confidence": 0.86,
  "matched": true,
  "seq_count": 30,
  "seq_len": 30,
  "landmarks": {
    "face": [[0.5, 0.5], ...],
    "left_hand": [[0.2, 0.6], ...],
    "right_hand": [[0.7, 0.6], ...]
  }
}
```

### `GET /api/models`
Returns model versions and the active selection.

### `POST /api/models/select`
Set the active model version.

```json
{ "id": "base" }
```

### `GET /api/dev/uploads`
List uploaded training videos and metadata.

### `POST /api/dev/upload`
Upload a labeled video.

```
multipart/form-data
file: <video>
label: <text>
```

### `POST /api/dev/predict_video`
Run a quick prediction on an uploaded video.

```json
{ "upload_id": 1 }
```

### `POST /api/dev/train`
Train a new model version from extracted landmarks.

```json
{ "label": "Custom v1", "notes": "first pass", "epochs": 1, "batch_size": 4 }
```

### `POST /api/dev/extract_landmarks`
Extract landmarks from an uploaded video and store a compressed `.npz` file.

```json
{ "upload_id": 1 }
```

### `POST /api/feedback`
Get coaching feedback from a local Ollama model.

**Request**
```json
{
  "target": "hello",
  "prediction": "hello",
  "confidence": 0.82,
  "seq_count": 30,
  "seq_len": 30,
  "summary": {"hands": 1, "bbox": {"minX": 0.2, "minY": 0.3, "maxX": 0.6, "maxY": 0.8}},
  "model": "qwen2.5:3b"
}
```

**Response**
```json
{ "text": "Keep your fingers spread and move your hand slightly outward." }
```

## Config

Set these environment variables if needed:

- `DATABASE_URL` (default: `postgresql://signing:signing@localhost:5432/signing_tutorial`)
- `OLLAMA_BASE_URL` (default: `http://localhost:11434`)
- `OLLAMA_MODEL` (default: `qwen2.5:3b`)

## Frontend integration tips

- Use `getUserMedia` to capture video.
- Send JPEG frames to `/api/predict` at ~1–3 FPS.
- Trigger `/api/feedback` only on sign changes or user request.

## Database (Postgres)

Local default (Docker):

```bash
docker compose up -d
```

Default connection string:

```
postgresql://signing:signing@localhost:5432/signing_tutorial
```

Override with:

```
export DATABASE_URL=postgresql://USER:PASSWORD@HOST:PORT/DBNAME
```

The schema is in `db/schema.sql` and is auto-applied when the Docker container starts.
