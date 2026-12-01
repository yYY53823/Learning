from __future__ import annotations

import os
import random
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path
from typing import Iterator

from flask import Flask, jsonify, render_template, request


BASE_DIR = Path(__file__).resolve().parent
CONFIGURED_DATABASE = os.environ.get("VOCABULARY_DB")
DATABASE = Path(CONFIGURED_DATABASE).expanduser() if CONFIGURED_DATABASE else BASE_DIR / "vocabulary.db"
if not DATABASE.is_absolute():
    raise RuntimeError("VOCABULARY_DB must be an absolute path to the existing database")
DATABASE = DATABASE.resolve()
APP_JS_VERSION = sha256((BASE_DIR / "static" / "app.js").read_bytes()).hexdigest()[:16]

app = Flask(__name__)
app.config["JSON_AS_ASCII"] = False


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def get_db() -> Iterator[sqlite3.Connection]:
    if CONFIGURED_DATABASE:
        # A deployed database path must not silently create an empty database.
        connection = sqlite3.connect(f"{DATABASE.as_uri()}?mode=rw", uri=True)
    else:
        connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def init_db() -> None:
    with get_db() as db:
        if CONFIGURED_DATABASE:
            db.execute(
                """SELECT id, english, chinese, note, unfamiliar, level, correct_count,
                          wrong_count, next_review_at, created_at, updated_at
                   FROM words LIMIT 0"""
            )
            return
        db.execute(
            """
            CREATE TABLE IF NOT EXISTS words (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                english TEXT NOT NULL COLLATE NOCASE UNIQUE,
                chinese TEXT NOT NULL,
                note TEXT NOT NULL DEFAULT '',
                unfamiliar INTEGER NOT NULL DEFAULT 0,
                level INTEGER NOT NULL DEFAULT 0,
                correct_count INTEGER NOT NULL DEFAULT 0,
                wrong_count INTEGER NOT NULL DEFAULT 0,
                next_review_at TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )


def serialize_word(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "english": row["english"],
        "chinese": row["chinese"],
        "note": row["note"],
        "unfamiliar": bool(row["unfamiliar"]),
        "level": row["level"],
        "correct_count": row["correct_count"],
        "wrong_count": row["wrong_count"],
        "next_review_at": row["next_review_at"],
        "created_at": row["created_at"],
    }


@app.get("/")
def index():
    return render_template("index.html", app_js_version=APP_JS_VERSION)


@app.get("/api/words")
def list_words():
    query = request.args.get("q", "").strip()
    unfamiliar_only = request.args.get("unfamiliar") == "1"
    sql = "SELECT * FROM words WHERE 1=1"
    params: list[object] = []
    if query:
        sql += " AND (english LIKE ? OR chinese LIKE ?)"
        params.extend([f"%{query}%", f"%{query}%"])
    if unfamiliar_only:
        sql += " AND unfamiliar = 1"
    sql += " ORDER BY unfamiliar DESC, created_at DESC"
    with get_db() as db:
        rows = db.execute(sql, params).fetchall()
    return jsonify([serialize_word(row) for row in rows])


@app.post("/api/words")
def create_word():
    data = request.get_json(silent=True) or {}
    english = str(data.get("english", "")).strip()
    chinese = str(data.get("chinese", "")).strip()
    note = str(data.get("note", "")).strip()
    if not english or not chinese:
        return jsonify({"error": "英文和中文释义都不能为空"}), 400
    timestamp = now_iso()
    try:
        with get_db() as db:
            cursor = db.execute(
                """
                INSERT INTO words
                (english, chinese, note, next_review_at, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (english, chinese, note, timestamp, timestamp, timestamp),
            )
            word_id = cursor.lastrowid
            row = db.execute("SELECT * FROM words WHERE id = ?", (word_id,)).fetchone()
    except sqlite3.IntegrityError:
        return jsonify({"error": "这个单词已经录入过啦"}), 409
    return jsonify(serialize_word(row)), 201


@app.patch("/api/words/<int:word_id>")
def update_word(word_id: int):
    data = request.get_json(silent=True) or {}
    allowed = {"english", "chinese", "note", "unfamiliar"}
    updates = {key: data[key] for key in allowed if key in data}
    if not updates:
        return jsonify({"error": "没有需要更新的内容"}), 400
    if "unfamiliar" in updates:
        updates["unfamiliar"] = int(bool(updates["unfamiliar"]))
    for key in ("english", "chinese", "note"):
        if key in updates:
            updates[key] = str(updates[key]).strip()
    if updates.get("english") == "" or updates.get("chinese") == "":
        return jsonify({"error": "英文和中文释义都不能为空"}), 400
    updates["updated_at"] = now_iso()
    clause = ", ".join(f"{key} = ?" for key in updates)
    try:
        with get_db() as db:
            cursor = db.execute(
                f"UPDATE words SET {clause} WHERE id = ?",
                [*updates.values(), word_id],
            )
            if cursor.rowcount == 0:
                return jsonify({"error": "单词不存在"}), 404
            row = db.execute("SELECT * FROM words WHERE id = ?", (word_id,)).fetchone()
    except sqlite3.IntegrityError:
        return jsonify({"error": "这个单词已经存在"}), 409
    return jsonify(serialize_word(row))


@app.delete("/api/words/<int:word_id>")
def delete_word(word_id: int):
    with get_db() as db:
        cursor = db.execute("DELETE FROM words WHERE id = ?", (word_id,))
    if cursor.rowcount == 0:
        return jsonify({"error": "单词不存在"}), 404
    return jsonify({"ok": True})


@app.get("/api/review/next")
def next_review():
    mode = request.args.get("mode", "en-zh")
    pool = request.args.get("pool", "due")
    if mode not in {"en-zh", "zh-en", "spell"}:
        mode = "en-zh"
    now = now_iso()
    sql = "SELECT * FROM words"
    params: list[object] = []
    if pool == "unfamiliar":
        sql += " WHERE unfamiliar = 1"
    elif pool == "due":
        sql += " WHERE next_review_at <= ?"
        params.append(now)
    sql += " ORDER BY RANDOM() LIMIT 1"
    with get_db() as db:
        row = db.execute(sql, params).fetchone()
        if row is None and pool == "due":
            row = db.execute("SELECT * FROM words ORDER BY RANDOM() LIMIT 1").fetchone()
    if row is None:
        return jsonify({"word": None})
    word = serialize_word(row)
    word["prompt"] = word["english"] if mode == "en-zh" else word["chinese"]
    return jsonify({"word": word})


@app.post("/api/review/<int:word_id>")
def submit_review(word_id: int):
    data = request.get_json(silent=True) or {}
    correct = bool(data.get("correct"))
    with get_db() as db:
        row = db.execute("SELECT * FROM words WHERE id = ?", (word_id,)).fetchone()
        if row is None:
            return jsonify({"error": "单词不存在"}), 404

        if correct:
            level = min(row["level"] + 1, 6)
            intervals = [0, 1, 2, 4, 7, 15, 30]
            next_review = datetime.now(timezone.utc) + timedelta(days=intervals[level])
            unfamiliar = 0 if level >= 3 else row["unfamiliar"]
            correct_count = row["correct_count"] + 1
            wrong_count = row["wrong_count"]
        else:
            level = max(row["level"] - 1, 0)
            next_review = datetime.now(timezone.utc) + timedelta(minutes=10)
            unfamiliar = 1
            correct_count = row["correct_count"]
            wrong_count = row["wrong_count"] + 1

        db.execute(
            """
            UPDATE words
            SET level = ?, correct_count = ?, wrong_count = ?, unfamiliar = ?,
                next_review_at = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                level, correct_count, wrong_count, unfamiliar,
                next_review.isoformat(timespec="seconds"), now_iso(), word_id,
            ),
        )
        updated = db.execute("SELECT * FROM words WHERE id = ?", (word_id,)).fetchone()
    return jsonify(serialize_word(updated))


@app.get("/api/stats")
def stats():
    now = now_iso()
    with get_db() as db:
        row = db.execute(
            """
            SELECT
                COUNT(*) AS total,
                COALESCE(SUM(unfamiliar), 0) AS unfamiliar,
                COALESCE(SUM(CASE WHEN next_review_at <= ? THEN 1 ELSE 0 END), 0) AS due,
                COALESCE(SUM(correct_count), 0) AS correct,
                COALESCE(SUM(wrong_count), 0) AS wrong
            FROM words
            """,
            (now,),
        ).fetchone()
    attempts = row["correct"] + row["wrong"]
    accuracy = round(row["correct"] / attempts * 100) if attempts else 0
    return jsonify({
        "total": row["total"],
        "unfamiliar": row["unfamiliar"],
        "due": row["due"],
        "accuracy": accuracy,
    })


init_db()

if __name__ == "__main__":
    app.run(debug=True, port=5000)
