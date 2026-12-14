"""Lịch sử tự nguyện, tách theo mã trình duyệt. Không lưu URL đầy đủ."""
from contextlib import closing, contextmanager
import hashlib
import os
from pathlib import Path
import sqlite3
from urllib.parse import urlsplit


@contextmanager
def database():
    path = Path(os.environ.get("PHISHSHIELD_DB", Path.home() / ".phishshield" / "history.sqlite3"))
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path, timeout=3)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute("""CREATE TABLE IF NOT EXISTS checks (
            id INTEGER PRIMARY KEY AUTOINCREMENT, owner TEXT NOT NULL, host TEXT NOT NULL,
            mode TEXT NOT NULL, prediction INTEGER, score REAL, created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""")
        db.execute("CREATE INDEX IF NOT EXISTS owner_idx ON checks(owner, id)")
        db.execute("CREATE INDEX IF NOT EXISTS time_idx ON checks(created)")
        db.execute("DELETE FROM checks WHERE created < datetime('now','-30 days')")
        yield db


def owner(token):
    return hashlib.sha256(token.encode()).hexdigest()


def save(token, url, mode, result):
    host = urlsplit(url if "://" in url else "https://" + url).hostname
    if not host:
        raise ValueError("Thiếu tên miền")
    with database() as db:
        db.execute("INSERT INTO checks(owner,host,mode,prediction,score) VALUES(?,?,?,?,?)",
                   (owner(token), host, mode, result["prediction"], result["phishing_probability"]))


def recent(token):
    with database() as db:
        return [dict(row) for row in db.execute(
            "SELECT id,host,mode,prediction,score,created FROM checks WHERE owner=? AND (mode='v3.1' OR mode LIKE 'v3.2-%') ORDER BY id DESC LIMIT 100",
            (owner(token),))]


def delete(token):
    with database() as db:
        return db.execute("DELETE FROM checks WHERE owner=?", (owner(token),)).rowcount


def stats():
    with database() as db:
        days = db.execute("""SELECT substr(created,1,10) AS day, COUNT(*) AS total,
            SUM(prediction IS 0) AS flagged, SUM(prediction IS NULL) AS inconclusive,
            SUM(mode IN ('v3.1','v3.2-url')) AS url_model, SUM(mode='v3.2-main') AS main_model,
            SUM(mode='v3.2-page') AS page_model, SUM(mode='v3.2-network') AS network_model
            FROM checks WHERE mode='v3.1' OR mode LIKE 'v3.2-%' GROUP BY day ORDER BY day DESC""").fetchall()
    return {"days": [dict(day) for day in days],
            **{key: sum(day[key] for day in days) for key in ("total", "flagged", "inconclusive", "url_model", "main_model", "page_model", "network_model")}}
