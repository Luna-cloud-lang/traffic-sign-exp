"""SQLite 每次操作使用独立连接，批量处理线程与请求线程共享 WAL 数据库。"""
import json
import sqlite3
from collections import Counter
from contextlib import contextmanager
from datetime import date, timedelta, datetime
from pathlib import Path

DEFAULT = dict(conf=.25, iou=.45, imgsz=640, theme="light", name="本地用户",
               school="", model="yolov8-epw.pt")


class Store:
    def __init__(self, home, initial_model=None):
        self.defaults = DEFAULT.copy()
        if initial_model:
            self.defaults["model"] = initial_model
        self.home = Path(home)
        self.media = self.home / "media"
        self.media.mkdir(parents=True, exist_ok=True)
        with self.db() as con:
            con.executescript("""
              PRAGMA journal_mode=WAL;
              CREATE TABLE IF NOT EXISTS settings(id INTEGER PRIMARY KEY, payload TEXT);
              CREATE TABLE IF NOT EXISTS records(
                id INTEGER PRIMARY KEY AUTOINCREMENT, created TEXT NOT NULL,
                kind TEXT NOT NULL, model TEXT NOT NULL, filename TEXT NOT NULL,
                original TEXT, result TEXT, ms REAL NOT NULL, frames INTEGER NOT NULL,
                details TEXT NOT NULL, conf REAL NOT NULL, iou REAL NOT NULL);
              CREATE INDEX IF NOT EXISTS ix_date ON records(created);
            """)

    @contextmanager
    def db(self):
        con = sqlite3.connect(self.home / "zhilu.sqlite3", timeout=15)
        con.row_factory = sqlite3.Row
        try:
            with con:
                yield con
        finally:
            con.close()

    def settings(self, values=None):
        with self.db() as con:
            row = con.execute("SELECT payload FROM settings WHERE id=1").fetchone()
            obj = {**self.defaults, **(json.loads(row[0]) if row else {})}
            if values is not None:
                obj.update(values)
                con.execute("INSERT OR REPLACE INTO settings VALUES(1,?)", (json.dumps(obj),))
            return obj

    def add(self, kind, model, filename, original, result, ms, frames, details, conf, iou):
        with self.db() as con:
            cur = con.execute("""INSERT INTO records(created,kind,model,filename,original,result,
              ms,frames,details,conf,iou) VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
              (datetime.now().isoformat(timespec="seconds", sep=" "), kind, model, filename,
               original, result, round(ms, 3), frames, json.dumps(details, ensure_ascii=False), conf, iou))
            rid = cur.lastrowid
        return self.one(rid)

    @staticmethod
    def unpack(row):
        d = dict(row)
        d["details"] = json.loads(d["details"])
        d["total"] = sum(t.get("count", 1) for t in d["details"])
        d["classes"] = sorted(set(t["name"] for t in d["details"]))
        return d

    def one(self, rid):
        with self.db() as con:
            r = con.execute("SELECT * FROM records WHERE id=?", (rid,)).fetchone()
        if not r:
            raise LookupError("记录不存在")
        return self.unpack(r)

    def delete(self, rid):
        r = self.one(rid)
        with self.db() as con:
            con.execute("DELETE FROM records WHERE id=?", (rid,))
        for key in ("original", "result"):
            if r[key]:
                (self.media / r[key]).unlink(missing_ok=True)

    def search(self, q="", start="", end="", category=""):
        sql, values = "SELECT * FROM records WHERE 1=1", []
        if q:
            sql += " AND (instr(filename,?) OR instr(model,?) OR instr(details,?))"
            values.extend([q] * 3)
        if start:
            sql += " AND created>=?"
            values.append(date.fromisoformat(start).isoformat())
        if end:
            sql += " AND created<?"
            values.append((date.fromisoformat(end)+timedelta(days=1)).isoformat())
        if category:
            sql += " AND EXISTS(SELECT 1 FROM json_each(details) WHERE json_extract(value,'$.name')=?)"
            values.append(category)
        with self.db() as con:
            return [self.unpack(row) for row in con.execute(sql+" ORDER BY id DESC", values)]

    def stats(self):
        rows = self.search()
        today = date.today()
        days = {(today-timedelta(days=i)).isoformat(): 0 for i in reversed(range(7))}
        classes = Counter()
        speed = dict.fromkeys(["<50", "50–99", "100–199", "≥200"], 0)
        conf = [0] * 10
        for r in rows:
            day = r["created"][:10]
            if day in days:
                days[day] += 1
            speed[list(speed)[sum(r["ms"] >= k for k in (50, 100, 200))]] += 1
            for d in r["details"]:
                classes[d["name"]] += d.get("count", 1)
                conf[min(9, int(d["score"]*10))] += 1
        return dict(count=len(rows), today=days[today.isoformat()], total=sum(classes.values()),
                    avg=round(sum(r["ms"] for r in rows)/len(rows), 1) if rows else None,
                    trend=days, classes=dict(classes.most_common()), speed=speed, confidence=conf,
                    recent=rows[:5])
