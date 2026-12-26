from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from .config import DB_PATH


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class NovelRadarDB:
    """SQLite repository for books, daily ranking snapshots, and AI radar analyses."""

    def __init__(self, db_path: Path | str = DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_schema()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=30)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def init_schema(self) -> None:
        with self.connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS books (
                    book_uid TEXT PRIMARY KEY,
                    platform TEXT NOT NULL,
                    external_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    author TEXT NOT NULL DEFAULT '',
                    raw_category TEXT NOT NULL DEFAULT '',
                    sub_category TEXT NOT NULL DEFAULT '',
                    genre TEXT NOT NULL DEFAULT '',
                    tags_json TEXT NOT NULL DEFAULT '[]',
                    status TEXT NOT NULL DEFAULT '',
                    word_count_text TEXT NOT NULL DEFAULT '',
                    word_count_num REAL NOT NULL DEFAULT 0,
                    abstract TEXT NOT NULL DEFAULT '',
                    cover_url TEXT NOT NULL DEFAULT '',
                    book_url TEXT NOT NULL DEFAULT '',
                    latest_chapter TEXT NOT NULL DEFAULT '',
                    updated_text TEXT NOT NULL DEFAULT '',
                    first_seen_date TEXT NOT NULL,
                    last_seen_date TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS rank_snapshots (
                    snapshot_date TEXT NOT NULL,
                    platform TEXT NOT NULL,
                    board_key TEXT NOT NULL,
                    rank_pos INTEGER NOT NULL,
                    book_uid TEXT NOT NULL,
                    heat_text TEXT NOT NULL DEFAULT '',
                    heat_value REAL NOT NULL DEFAULT 0,
                    captured_at TEXT NOT NULL,
                    PRIMARY KEY (snapshot_date, platform, board_key, rank_pos),
                    FOREIGN KEY (book_uid) REFERENCES books(book_uid)
                );

                CREATE INDEX IF NOT EXISTS idx_snapshots_book_board
                    ON rank_snapshots(book_uid, platform, board_key, snapshot_date);

                CREATE INDEX IF NOT EXISTS idx_snapshots_date_platform
                    ON rank_snapshots(snapshot_date, platform, board_key);

                CREATE TABLE IF NOT EXISTS book_ai_cache (
                    book_uid TEXT PRIMARY KEY,
                    engine TEXT NOT NULL DEFAULT 'heuristic',
                    analysis_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS scrape_runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    snapshot_date TEXT NOT NULL,
                    started_at TEXT NOT NULL,
                    finished_at TEXT NOT NULL,
                    total_records INTEGER NOT NULL DEFAULT 0,
                    platform_summary_json TEXT NOT NULL DEFAULT '{}',
                    status TEXT NOT NULL DEFAULT 'ok'
                );

                CREATE TABLE IF NOT EXISTS daily_ai_briefs (
                    snapshot_date TEXT PRIMARY KEY,
                    engine TEXT NOT NULL DEFAULT 'radar-heuristic-v2',
                    brief_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                """
            )

    def get_cached_book(self, book_uid: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM books WHERE book_uid = ?", (book_uid,)).fetchone()
            return dict(row) if row else None

    def upsert_books_and_snapshots(
        self,
        snapshot_date: str,
        records: list[dict[str, Any]],
        captured_at: str | None = None,
    ) -> int:
        ts = captured_at or utc_now_iso()
        if not records:
            return 0
        # Deduplicate within same (platform, board_key) by rank_pos
        with self.connect() as conn:
            # Remove existing rows for the platforms being refreshed on snapshot_date so re-runs and board changes are idempotent
            platforms_seen = {r["platform"] for r in records}
            for platform in platforms_seen:
                conn.execute(
                    "DELETE FROM rank_snapshots WHERE snapshot_date = ? AND platform = ?",
                    (snapshot_date, platform),
                )

            inserted = 0
            for r in records:
                tags_json = json.dumps(r.get("tags", []), ensure_ascii=False)
                conn.execute(
                    """
                    INSERT INTO books (
                        book_uid, platform, external_id, title, author,
                        raw_category, sub_category, genre, tags_json, status,
                        word_count_text, word_count_num, abstract, cover_url, book_url,
                        latest_chapter, updated_text, first_seen_date, last_seen_date, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(book_uid) DO UPDATE SET
                        title = CASE WHEN excluded.title != '' THEN excluded.title ELSE books.title END,
                        author = CASE WHEN excluded.author != '' THEN excluded.author ELSE books.author END,
                        raw_category = CASE WHEN excluded.raw_category != '' THEN excluded.raw_category ELSE books.raw_category END,
                        sub_category = CASE WHEN excluded.sub_category != '' THEN excluded.sub_category ELSE books.sub_category END,
                        genre = CASE WHEN excluded.genre != '' THEN excluded.genre ELSE books.genre END,
                        tags_json = CASE WHEN excluded.tags_json != '[]' THEN excluded.tags_json ELSE books.tags_json END,
                        status = CASE WHEN excluded.status != '' THEN excluded.status ELSE books.status END,
                        word_count_text = CASE WHEN excluded.word_count_text != '' THEN excluded.word_count_text ELSE books.word_count_text END,
                        word_count_num = CASE WHEN excluded.word_count_num > 0 THEN excluded.word_count_num ELSE books.word_count_num END,
                        abstract = CASE WHEN excluded.abstract != '' THEN excluded.abstract ELSE books.abstract END,
                        cover_url = CASE WHEN excluded.cover_url != '' THEN excluded.cover_url ELSE books.cover_url END,
                        book_url = CASE WHEN excluded.book_url != '' THEN excluded.book_url ELSE books.book_url END,
                        latest_chapter = CASE WHEN excluded.latest_chapter != '' THEN excluded.latest_chapter ELSE books.latest_chapter END,
                        updated_text = CASE WHEN excluded.updated_text != '' THEN excluded.updated_text ELSE books.updated_text END,
                        last_seen_date = excluded.last_seen_date,
                        updated_at = excluded.updated_at
                    """,
                    (
                        r["book_uid"],
                        r["platform"],
                        r["external_id"],
                        r["title"],
                        r.get("author", ""),
                        r.get("raw_category", ""),
                        r.get("sub_category", ""),
                        r.get("genre", ""),
                        tags_json,
                        r.get("status", ""),
                        r.get("word_count_text", ""),
                        float(r.get("word_count_num", 0.0)),
                        r.get("abstract", ""),
                        r.get("cover_url", ""),
                        r.get("book_url", ""),
                        r.get("latest_chapter", ""),
                        r.get("updated_text", ""),
                        snapshot_date,
                        snapshot_date,
                        ts,
                    ),
                )

                conn.execute(
                    """
                    INSERT OR REPLACE INTO rank_snapshots (
                        snapshot_date, platform, board_key, rank_pos,
                        book_uid, heat_text, heat_value, captured_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        snapshot_date,
                        r["platform"],
                        r["board_key"],
                        int(r["rank_pos"]),
                        r["book_uid"],
                        r.get("heat_text", ""),
                        float(r.get("heat_value", 0.0)),
                        ts,
                    ),
                )
                inserted += 1
        return inserted

    def record_scrape_run(
        self,
        snapshot_date: str,
        started_at: str,
        finished_at: str,
        total_records: int,
        platform_summary: dict[str, Any],
        status: str = "ok",
    ) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO scrape_runs (
                    snapshot_date, started_at, finished_at, total_records,
                    platform_summary_json, status
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    snapshot_date,
                    started_at,
                    finished_at,
                    total_records,
                    json.dumps(platform_summary, ensure_ascii=False),
                    status,
                ),
            )

    def get_snapshot_dates(self, limit: int = 30) -> list[str]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT DISTINCT snapshot_date FROM rank_snapshots ORDER BY snapshot_date DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [r["snapshot_date"] for r in rows]

    def get_latest_scrape_run(self) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM scrape_runs ORDER BY id DESC LIMIT 1").fetchone()
            if not row:
                return None
            out = dict(row)
            out["platform_summary"] = json.loads(out.pop("platform_summary_json", "{}") or "{}")
            return out

    def get_snapshot_entries(self, snapshot_date: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT
                    s.snapshot_date, s.platform, s.board_key, s.rank_pos,
                    s.heat_text, s.heat_value, s.captured_at,
                    b.book_uid, b.external_id, b.title, b.author,
                    b.raw_category, b.sub_category, b.genre, b.tags_json,
                    b.status, b.word_count_text, b.word_count_num,
                    b.abstract, b.cover_url, b.book_url,
                    b.latest_chapter, b.updated_text,
                    b.first_seen_date, b.last_seen_date
                FROM rank_snapshots s
                JOIN books b ON s.book_uid = b.book_uid
                WHERE s.snapshot_date = ?
                ORDER BY s.platform, s.board_key, s.rank_pos ASC
                """,
                (snapshot_date,),
            ).fetchall()
            result = []
            for row in rows:
                item = dict(row)
                item["tags"] = json.loads(item.pop("tags_json", "[]") or "[]")
                result.append(item)
            return result

    def get_rank_map_for_date(self, snapshot_date: str) -> dict[tuple[str, str, str], dict[str, Any]]:
        """Map (platform, board_key, book_uid) -> {rank_pos, heat_value} for delta calculation."""
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT platform, board_key, book_uid, rank_pos, heat_value
                FROM rank_snapshots
                WHERE snapshot_date = ?
                """,
                (snapshot_date,),
            ).fetchall()
            return {
                (r["platform"], r["board_key"], r["book_uid"]): {
                    "rank_pos": int(r["rank_pos"]),
                    "heat_value": float(r["heat_value"]),
                }
                for r in rows
            }

    def get_history_for_books(self, days: int = 30) -> dict[tuple[str, str, str], list[dict[str, Any]]]:
        """Return chronological history list per (platform, board_key, book_uid) over recent snapshot dates."""
        dates = list(reversed(self.get_snapshot_dates(limit=days)))
        if not dates:
            return {}
        placeholders = ",".join("?" for _ in dates)
        with self.connect() as conn:
            rows = conn.execute(
                f"""
                SELECT snapshot_date, platform, board_key, book_uid, rank_pos, heat_value
                FROM rank_snapshots
                WHERE snapshot_date IN ({placeholders})
                ORDER BY snapshot_date ASC
                """,
                dates,
            ).fetchall()
        history: dict[tuple[str, str, str], list[dict[str, Any]]] = {}
        for r in rows:
            key = (r["platform"], r["board_key"], r["book_uid"])
            history.setdefault(key, []).append(
                {
                    "date": r["snapshot_date"],
                    "rank": int(r["rank_pos"]),
                    "heat": float(r["heat_value"]),
                }
            )
        return history

    def get_book_detail(self, book_uid: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM books WHERE book_uid = ?", (book_uid,)).fetchone()
            if not row:
                return None
            book = dict(row)
            book["tags"] = json.loads(book.pop("tags_json", "[]") or "[]")
            snaps = conn.execute(
                """
                SELECT snapshot_date, board_key, rank_pos, heat_text, heat_value
                FROM rank_snapshots
                WHERE book_uid = ?
                ORDER BY snapshot_date ASC, board_key ASC
                """,
                (book_uid,),
            ).fetchall()
            book["snapshots"] = [dict(s) for s in snaps]
            return book

    def get_cached_ai_analysis(self, book_uid: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT engine, analysis_json, updated_at FROM book_ai_cache WHERE book_uid = ?",
                (book_uid,),
            ).fetchone()
            if not row:
                return None
            data = json.loads(row["analysis_json"])
            data["_engine"] = row["engine"]
            data["_updated_at"] = row["updated_at"]
            return data

    def save_ai_analysis(self, book_uid: str, engine: str, analysis: dict[str, Any]) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO book_ai_cache (book_uid, engine, analysis_json, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(book_uid) DO UPDATE SET
                    engine = excluded.engine,
                    analysis_json = excluded.analysis_json,
                    updated_at = excluded.updated_at
                """,
                (book_uid, engine, json.dumps(analysis, ensure_ascii=False), utc_now_iso()),
            )

    def get_dropped_entries(self, prev_date: str, curr_date: str) -> list[dict[str, Any]]:
        """Return books present on prev_date for (platform, board_key) that dropped off on curr_date."""
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT
                    p.platform, p.board_key, p.rank_pos AS prev_rank,
                    p.heat_text AS prev_heat_text, p.heat_value AS prev_heat_value,
                    b.book_uid, b.title, b.author, b.genre, b.cover_url, b.book_url, b.word_count_text
                FROM rank_snapshots p
                JOIN books b ON p.book_uid = b.book_uid
                WHERE p.snapshot_date = ?
                  AND NOT EXISTS (
                      SELECT 1 FROM rank_snapshots c
                      WHERE c.snapshot_date = ?
                        AND c.platform = p.platform
                        AND c.board_key = p.board_key
                        AND c.book_uid = p.book_uid
                  )
                ORDER BY p.rank_pos ASC
                """,
                (prev_date, curr_date),
            ).fetchall()
            return [dict(r) for r in rows]

    def get_genre_counts_for_date(self, snapshot_date: str) -> dict[str, int]:
        """Return unique book count per genre for a specific snapshot date."""
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT b.genre, COUNT(DISTINCT s.book_uid) AS cnt
                FROM rank_snapshots s
                JOIN books b ON s.book_uid = b.book_uid
                WHERE s.snapshot_date = ?
                GROUP BY b.genre
                """,
                (snapshot_date,),
            ).fetchall()
            return {r["genre"]: int(r["cnt"]) for r in rows}

    def get_daily_brief(self, snapshot_date: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT engine, brief_json, updated_at FROM daily_ai_briefs WHERE snapshot_date = ?",
                (snapshot_date,),
            ).fetchone()
            if not row:
                return None
            out = json.loads(row["brief_json"])
            out["_engine"] = row["engine"]
            out["_updated_at"] = row["updated_at"]
            return out

    def save_daily_brief(self, snapshot_date: str, engine: str, brief: dict[str, Any]) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO daily_ai_briefs (snapshot_date, engine, brief_json, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(snapshot_date) DO UPDATE SET
                    engine = excluded.engine,
                    brief_json = excluded.brief_json,
                    updated_at = excluded.updated_at
                """,
                (snapshot_date, engine, json.dumps(brief, ensure_ascii=False), utc_now_iso()),
            )
