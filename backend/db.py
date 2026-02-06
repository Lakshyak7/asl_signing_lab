from __future__ import annotations

import os
from dataclasses import dataclass

import psycopg


@dataclass
class DbConfig:
    url: str


def get_db_config() -> DbConfig:
    url = os.environ.get(
        "DATABASE_URL",
        "postgresql://signing:signing@localhost:5432/signing_tutorial",
    )
    return DbConfig(url=url)


def get_conn():
    cfg = get_db_config()
    return psycopg.connect(cfg.url)
