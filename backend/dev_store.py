from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, List

import psycopg

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = Path(__file__).resolve().parent / "data"
UPLOADS_DIR = DATA_DIR / "uploads"

UPLOADS_DIR.mkdir(parents=True, exist_ok=True)


def _db_url() -> str:
    return os.environ.get(
        "DATABASE_URL",
        "postgresql://signing:signing@localhost:5432/signing_tutorial",
    )


def _conn():
    return psycopg.connect(_db_url())

def ensure_tables() -> None:
    with _conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS sign_landmarks (
              id SERIAL PRIMARY KEY,
              video_id INTEGER NOT NULL,
              npz_path TEXT NOT NULL,
              created_at TIMESTAMP DEFAULT NOW()
            );
            """
        )
        conn.commit()


def list_versions() -> Dict[str, Any]:
    with _conn() as conn:
        cur = conn.cursor()
        cur.execute("SELECT key, value FROM settings WHERE key = 'active_model'")
        row = cur.fetchone()
        active = row[1] if row else None

        cur.execute(
            "SELECT version_id, label, path, notes, created_at FROM model_versions ORDER BY created_at"
        )
        versions = [
            {
                "id": r[0],
                "label": r[1],
                "path": r[2],
                "notes": r[3],
                "created_at": r[4].isoformat() if r[4] else None,
            }
            for r in cur.fetchall()
        ]

    return {"active": active, "versions": versions}


def ensure_base_version(path: str) -> Dict[str, Any]:
    data = list_versions()
    if data["versions"]:
        return data
    with _conn() as conn:
        conn.execute(
            "INSERT INTO model_versions (version_id, label, path, notes) VALUES (%s, %s, %s, %s)",
            ("base", "Base (vendor) weights", path, "Default vendor weights"),
        )
        conn.execute(
            "INSERT INTO settings (key, value) VALUES ('active_model', %s) "
            "ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, updated_at = NOW()",
            ("base",),
        )
        conn.commit()
    return list_versions()


def set_active_version(version_id: str) -> Dict[str, Any]:
    with _conn() as conn:
        conn.execute(
            "INSERT INTO settings (key, value) VALUES ('active_model', %s) "
            "ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, updated_at = NOW()",
            (version_id,),
        )
        conn.commit()
    return list_versions()


def create_version(label: str, path: str, notes: str | None = None) -> Dict[str, Any]:
    with _conn() as conn:
        cur = conn.cursor()
        version_id = f"custom-{int(__import__('time').time())}"
        cur.execute(
            "INSERT INTO model_versions (version_id, label, path, notes) VALUES (%s, %s, %s, %s)",
            (version_id, label, path, notes or ""),
        )
        conn.execute(
            "INSERT INTO settings (key, value) VALUES ('active_model', %s) "
            "ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, updated_at = NOW()",
            (version_id,),
        )
        conn.commit()
    return {
        "id": version_id,
        "label": label,
        "path": path,
        "notes": notes or "",
        "created_at": None,
    }


def load_uploads() -> List[Dict[str, Any]]:
    with _conn() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT v.id, v.label, v.file_path, v.created_at, l.npz_path
            FROM sign_videos v
            LEFT JOIN sign_landmarks l ON l.video_id = v.id
            ORDER BY v.created_at DESC
            """
        )
        return [
            {
                "id": r[0],
                "label": r[1],
                "file_path": r[2],
                "created_at": r[3].isoformat() if r[3] else None,
                "landmarks_path": r[4],
            }
            for r in cur.fetchall()
        ]


def add_upload(file_path: str, label: str | None) -> Dict[str, Any]:
    with _conn() as conn:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO sign_videos (label, file_path) VALUES (%s, %s) RETURNING id, created_at",
            (label or "", file_path),
        )
        row = cur.fetchone()
        conn.commit()
    return {
        "id": row[0],
        "label": label or "",
        "file_path": file_path,
        "created_at": row[1].isoformat() if row else None,
    }


def add_landmarks(video_id: int, npz_path: str) -> None:
    with _conn() as conn:
        conn.execute(
            "INSERT INTO sign_landmarks (video_id, npz_path) VALUES (%s, %s)",
            (video_id, npz_path),
        )
        conn.commit()
