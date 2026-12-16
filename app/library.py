"""History: saved transcripts and folders, in one SQLite file on this computer."""
import json
import os
import re
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

import audio

DATA = Path(os.environ.get("MUSHAKKAL_DATA") or Path(__file__).resolve().parent.parent / "data")
SCHEMA = """
CREATE TABLE IF NOT EXISTS folders (id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE);
CREATE TABLE IF NOT EXISTS sessions (
  id INTEGER PRIMARY KEY, title TEXT NOT NULL, folder_id INTEGER REFERENCES folders(id) ON DELETE SET NULL,
  source TEXT NOT NULL, mode TEXT NOT NULL, created REAL NOT NULL, audio_seconds REAL NOT NULL, work_seconds REAL NOT NULL,
  segments TEXT NOT NULL, search TEXT NOT NULL, file_key TEXT);
CREATE INDEX IF NOT EXISTS by_file ON sessions(file_key);
"""
LETTERS = str.maketrans("أإآٱىة", "اااايه")


@contextmanager
def _db():
    DATA.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DATA / "library.db", timeout=15)
    try:
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA foreign_keys = ON")
        con.executescript(SCHEMA)
        with con:
            yield con
    finally:
        con.close()


def searchable(text: str) -> str:
    """Forgiving search: ignore tashkeel, hamza forms, and the final ه/ة and ي/ى."""
    return re.sub(r"\s+", " ", audio.strip_tashkeel(text).translate(LETTERS).lower()).strip()


def _clean(segments) -> list[dict]:
    return [{"start": round(float(s["start"]), 2), "end": round(float(s["end"]), 2), "text": str(s["text"])} for s in segments if s["text"]]


def _joined(segments) -> str:
    return " ".join(s["text"] for s in segments)


def add(title, segments, source="file", mode="locked", audio_seconds=0.0, work_seconds=0.0, folder_id=None, file_key=None) -> int:
    segments, title = _clean(segments), title.strip() or "Untitled"
    with _db() as db:
        return db.execute(
            "INSERT INTO sessions (title, folder_id, source, mode, created, audio_seconds, work_seconds, segments, search, file_key) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (title, folder_id, source, mode, time.time(), audio_seconds, work_seconds, json.dumps(segments, ensure_ascii=False),
             searchable(title + " " + _joined(segments)), file_key)).lastrowid


def get(session_id: int) -> dict | None:
    with _db() as db:
        row = db.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
    if not row:
        return None
    s = {k: row[k] for k in row.keys() if k not in ("search", "file_key")}
    s["segments"] = json.loads(s["segments"])
    s["text"] = _joined(s["segments"])
    s["plain"] = audio.strip_tashkeel(s["text"])
    return s


def update(session_id: int, **changes) -> bool:
    """Any of: title, folder_id, segments, audio_seconds, work_seconds."""
    old = get(session_id)
    if not old:
        return False
    new = {k: changes.get(k, old[k]) for k in ("title", "folder_id", "segments", "audio_seconds", "work_seconds")}
    new["title"] = str(new["title"]).strip() or old["title"]
    segments = _clean(new["segments"])
    with _db() as db:
        db.execute("UPDATE sessions SET title=?, folder_id=?, audio_seconds=?, work_seconds=?, segments=?, search=? WHERE id=?",
                   (new["title"], new["folder_id"], new["audio_seconds"], new["work_seconds"], json.dumps(segments, ensure_ascii=False),
                    searchable(new["title"] + " " + _joined(segments)), session_id))
    return True


def delete(session_id: int):
    with _db() as db:
        db.execute("DELETE FROM sessions WHERE id = ?", (session_id,))


def browse(query: str = "", folder: str = "", limit: int = 500) -> dict:
    """folder: '' for all, 'none' for transcripts without a folder, or a folder id."""
    where, args = [], []
    for word in searchable(query).split():
        where.append("instr(search, ?) > 0")
        args.append(word)
    if folder == "none":
        where.append("folder_id IS NULL")
    elif folder:
        where.append("folder_id = ?")
        args.append(int(folder))
    with _db() as db:
        rows = db.execute("SELECT id, title, folder_id, source, mode, created, audio_seconds, work_seconds, coalesce(json_extract(segments, '$[0].text'), '') AS preview "
                          f"FROM sessions {'WHERE ' + ' AND '.join(where) if where else ''} ORDER BY created DESC, id DESC LIMIT ?", (*args, limit)).fetchall()
        folders = db.execute("SELECT f.id, f.name, count(s.id) AS count FROM folders f LEFT JOIN sessions s ON s.folder_id = f.id GROUP BY f.id ORDER BY f.name").fetchall()
        totals = db.execute("SELECT count(*) AS count, coalesce(sum(audio_seconds), 0) AS audio_seconds, coalesce(sum(work_seconds), 0) AS work_seconds FROM sessions").fetchone()
    return {"sessions": [{**dict(r), "preview": audio.strip_tashkeel(r["preview"])[:160]} for r in rows], "folders": [dict(r) for r in folders], "totals": dict(totals)}


def folder_id(name: str) -> int:
    """The folder with this name, created if needed."""
    name = name.strip()
    if not name:
        raise ValueError("A folder needs a name")
    with _db() as db:
        db.execute("INSERT OR IGNORE INTO folders (name) VALUES (?)", (name,))
        return db.execute("SELECT id FROM folders WHERE name = ?", (name,)).fetchone()["id"]


def rename_folder(fid: int, name: str):
    if not name.strip():
        raise ValueError("A folder needs a name")
    try:
        with _db() as db:
            db.execute("UPDATE folders SET name = ? WHERE id = ?", (name.strip(), fid))
    except sqlite3.IntegrityError:
        raise ValueError("There is already a folder with this name")


def delete_folder(fid: int):
    """The transcripts inside are kept, without a folder."""
    with _db() as db:
        db.execute("DELETE FROM folders WHERE id = ?", (fid,))


def has_file(key: str) -> bool:
    with _db() as db:
        return db.execute("SELECT 1 FROM sessions WHERE file_key = ?", (key,)).fetchone() is not None
