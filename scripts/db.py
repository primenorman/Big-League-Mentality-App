"""
Database schema and writer functions for the AI Landscape Tracker.
Self-contained — no external dependencies beyond sqlite3.
"""

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "data" / "tracker.db"

SCHEMA_SQL = """
-- AI model rankings from benchmark leaderboards
CREATE TABLE IF NOT EXISTS ai_models (
    date TEXT NOT NULL,
    category TEXT NOT NULL,
    source TEXT NOT NULL,
    model_id TEXT NOT NULL,
    model_name TEXT NOT NULL,
    provider TEXT,
    elo_score REAL,
    quality_index REAL,
    speed_score REAL,
    price_input REAL,
    price_output REAL,
    context_length INTEGER,
    rank_in_category INTEGER,
    metadata TEXT,
    PRIMARY KEY (date, category, source, model_id)
);

-- Scan log (tracks daily scans and change detection)
CREATE TABLE IF NOT EXISTS ai_scan_log (
    scan_date TEXT NOT NULL,
    scan_type TEXT NOT NULL,
    categories_scanned TEXT,
    new_models_found INTEGER DEFAULT 0,
    ranking_changes INTEGER DEFAULT 0,
    docs_updated TEXT,
    cost_usd REAL DEFAULT 0,
    duration_seconds REAL,
    summary TEXT,
    PRIMARY KEY (scan_date, scan_type)
);

-- Collection log (audit trail)
CREATE TABLE IF NOT EXISTS collection_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    collected_at TEXT NOT NULL,
    source TEXT NOT NULL,
    status TEXT NOT NULL,
    reason TEXT,
    records_written INTEGER DEFAULT 0
);
"""


def init_db() -> sqlite3.Connection:
    """Initialize the database and return a connection."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.executescript(SCHEMA_SQL)
    return conn


def write_ai_models(conn: sqlite3.Connection, result: dict, date: str) -> int:
    """Write AI model ranking data to database. Returns number of records written."""
    if result.get("status") != "success":
        return 0

    source_name = result.get("source", "unknown")
    models = result.get("data", {}).get("models", [])
    records = 0

    for model in models:
        meta = model.get("metadata")
        meta_str = json.dumps(meta) if meta else None

        conn.execute(
            "INSERT OR REPLACE INTO ai_models "
            "(date, category, source, model_id, model_name, provider, "
            "elo_score, quality_index, speed_score, price_input, price_output, "
            "context_length, rank_in_category, metadata) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (date, model.get("category", "unknown"), source_name,
             model.get("model_id", ""), model.get("model_name", ""),
             model.get("provider"), model.get("elo_score"),
             model.get("quality_index"), model.get("speed_score"),
             model.get("price_input"), model.get("price_output"),
             model.get("context_length"), model.get("rank_in_category"),
             meta_str)
        )
        records += 1

    conn.commit()
    return records


def write_scan_log(conn: sqlite3.Connection, scan_date: str, scan_type: str,
                   categories: str, new_models: int, ranking_changes: int,
                   summary: str, duration: float = 0):
    """Log a scan run."""
    conn.execute(
        "INSERT OR REPLACE INTO ai_scan_log "
        "(scan_date, scan_type, categories_scanned, new_models_found, "
        "ranking_changes, docs_updated, cost_usd, duration_seconds, summary) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (scan_date, scan_type, categories, new_models, ranking_changes,
         None, 0, duration, summary)
    )
    conn.commit()
