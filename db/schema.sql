CREATE TABLE IF NOT EXISTS sign_videos (
  id SERIAL PRIMARY KEY,
  label TEXT NOT NULL,
  file_path TEXT NOT NULL,
  created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS sign_landmarks (
  id SERIAL PRIMARY KEY,
  video_id INTEGER NOT NULL,
  npz_path TEXT NOT NULL,
  created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS model_versions (
  id SERIAL PRIMARY KEY,
  version_id TEXT NOT NULL,
  label TEXT NOT NULL,
  path TEXT NOT NULL,
  notes TEXT,
  created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS settings (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL,
  updated_at TIMESTAMP DEFAULT NOW()
);
