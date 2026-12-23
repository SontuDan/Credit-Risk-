"""Baza de date a aplicatiei (SQLite): utilizatori, sesiuni, jurnalul deciziilor, coada manuala, chei API."""
from __future__ import annotations

import hashlib
import json
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta

from .settings import APP_DB, SESSION_HOURS

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    username TEXT PRIMARY KEY, pw_hash TEXT NOT NULL, salt TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('admin', 'analist', 'ofiter')), created TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY, username TEXT NOT NULL, role TEXT NOT NULL, expires TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS decisions (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, username TEXT, source TEXT NOT NULL,
    application_ref TEXT, model_version TEXT NOT NULL, pd REAL, score INTEGER, grade TEXT,
    decision TEXT NOT NULL, input_json TEXT NOT NULL, result_json TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS review_queue (
    id INTEGER PRIMARY KEY AUTOINCREMENT, decision_id INTEGER NOT NULL REFERENCES decisions(id),
    ts TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'in_asteptare', reviewer TEXT, final_decision TEXT,
    comment TEXT, reviewed_ts TEXT);
CREATE TABLE IF NOT EXISTS api_keys (
    key_hash TEXT PRIMARY KEY, name TEXT NOT NULL, created TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS batch_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, username TEXT, file_name TEXT, rows INTEGER NOT NULL,
    model_version TEXT NOT NULL, summary_json TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS ix_decisions_ts ON decisions(ts);
"""

DEFAULT_USERS = [("admin", "admin", "Admin#2026"), ("analist", "analist", "Analist#2026"), ("ofiter", "ofiter", "Ofiter#2026")]


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _hash(pw: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", pw.encode(), salt.encode(), 200_000).hex()


@contextmanager
def connect():
    APP_DB.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(APP_DB, timeout=10)
    con.row_factory = sqlite3.Row
    try:
        yield con
        con.commit()
    finally:
        con.close()


def init_db() -> None:
    with connect() as con:
        con.executescript(SCHEMA)
        # migrare pentru bazele create de versiunile anterioare: cheile API pot fi revocate
        cols = {r["name"] for r in con.execute("PRAGMA table_info(api_keys)")}
        if "revoked" not in cols:
            con.execute("ALTER TABLE api_keys ADD COLUMN revoked TEXT")
        if "prefix" not in cols:
            con.execute("ALTER TABLE api_keys ADD COLUMN prefix TEXT")
        if con.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
            for user, role, pw in DEFAULT_USERS:
                salt = secrets.token_hex(16)
                con.execute("INSERT INTO users VALUES (?,?,?,?,?)", (user, _hash(pw, salt), salt, role, _now()))


# --------------------------------------------------------------------------- autentificare
def login(username: str, password: str) -> dict | None:
    with connect() as con:
        row = con.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        if not row or not secrets.compare_digest(row["pw_hash"], _hash(password, row["salt"])):
            return None
        token = secrets.token_urlsafe(32)
        exp = (datetime.now() + timedelta(hours=SESSION_HOURS)).isoformat(timespec="seconds")
        con.execute("INSERT INTO sessions VALUES (?,?,?,?)",
                    (hashlib.sha256(token.encode()).hexdigest(), username, row["role"], exp))
        return {"token": token, "username": username, "role": row["role"], "expires": exp}


def session(token: str) -> dict | None:
    with connect() as con:
        row = con.execute("SELECT * FROM sessions WHERE token_hash = ?",
                          (hashlib.sha256(token.encode()).hexdigest(),)).fetchone()
        if not row or row["expires"] < _now():
            return None
        return {"username": row["username"], "role": row["role"]}


def logout(token: str) -> None:
    with connect() as con:
        con.execute("DELETE FROM sessions WHERE token_hash = ?", (hashlib.sha256(token.encode()).hexdigest(),))


def check_password(username: str, password: str) -> bool:
    with connect() as con:
        row = con.execute("SELECT pw_hash, salt FROM users WHERE username = ?", (username,)).fetchone()
    return bool(row) and secrets.compare_digest(row["pw_hash"], _hash(password, row["salt"]))


def change_password(username: str, new_pw: str, keep_token: str | None = None) -> None:
    """Schimba parola si inchide celelalte sesiuni ale utilizatorului (ramane doar sesiunea curenta)."""
    salt = secrets.token_hex(16)
    keep = hashlib.sha256(keep_token.encode()).hexdigest() if keep_token else ""
    with connect() as con:
        con.execute("UPDATE users SET pw_hash = ?, salt = ? WHERE username = ?", (_hash(new_pw, salt), salt, username))
        con.execute("DELETE FROM sessions WHERE username = ? AND token_hash <> ?", (username, keep))


def create_api_key(name: str) -> str:
    """Creeaza o cheie API activa. Numele trebuie sa fie unic printre cheile active."""
    with connect() as con:
        if con.execute("SELECT 1 FROM api_keys WHERE name = ? AND revoked IS NULL", (name,)).fetchone():
            raise ValueError(f"Exista deja o cheie activa cu numele '{name}'")
        key = "crs_" + secrets.token_urlsafe(24)
        con.execute("INSERT INTO api_keys (key_hash, name, created, prefix) VALUES (?,?,?,?)",
                    (hashlib.sha256(key.encode()).hexdigest(), name, _now(), key[:8]))
    return key


def list_api_keys() -> list[dict]:
    with connect() as con:
        return [dict(r) for r in con.execute(
            "SELECT rowid AS id, name, prefix, created, revoked FROM api_keys ORDER BY revoked IS NOT NULL, created DESC")]


def revoke_api_key(key_id: int) -> bool:
    with connect() as con:
        cur = con.execute("UPDATE api_keys SET revoked = ? WHERE rowid = ? AND revoked IS NULL", (_now(), key_id))
        return cur.rowcount == 1


def check_api_key(key: str) -> str | None:
    with connect() as con:
        row = con.execute("SELECT name FROM api_keys WHERE key_hash = ? AND revoked IS NULL",
                          (hashlib.sha256(key.encode()).hexdigest(),)).fetchone()
        return row["name"] if row else None


def log_batch(username: str | None, file_name: str | None, rows: int, model_version: str, summary: dict) -> int:
    with connect() as con:
        cur = con.execute("INSERT INTO batch_log (ts, username, file_name, rows, model_version, summary_json)"
                          " VALUES (?,?,?,?,?,?)", (_now(), username, file_name, rows, model_version,
                                                     json.dumps(summary, ensure_ascii=False)))
        return cur.lastrowid


def batches(limit: int = 50) -> list[dict]:
    with connect() as con:
        rows = [dict(r) for r in con.execute("SELECT * FROM batch_log ORDER BY id DESC LIMIT ?", (limit,))]
    for r in rows:
        r["summary"] = json.loads(r.pop("summary_json"))
    return rows


def list_users() -> list[dict]:
    with connect() as con:
        return [dict(r) for r in con.execute("SELECT username, role, created FROM users ORDER BY username")]


# --------------------------------------------------------------------------- jurnal si coada manuala
def log_decision(username: str | None, source: str, ref: str | None, result: dict) -> int:
    """Jurnalizeaza fiecare evaluare. O cerere din zona gri intra in coada manuala o singura data: daca aceeasi
    cerere (aceleasi date de intrare) asteapta deja un ofiter, reevaluarea nu deschide un dosar nou."""
    input_json = json.dumps(result["input"], ensure_ascii=False, default=str, sort_keys=True)
    with connect() as con:
        cur = con.execute(
            "INSERT INTO decisions (ts, username, source, application_ref, model_version, pd, score, grade, decision,"
            " input_json, result_json) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (_now(), username, source, ref, result["model_version"], result["pd"], result["score"], result["grade"],
             result["decision"], input_json,
             json.dumps({k: v for k, v in result.items() if k != "input"}, ensure_ascii=False, default=str)))
        did = cur.lastrowid
        if result["decision"] == "Examinare manuala":
            dup = con.execute("SELECT 1 FROM review_queue q JOIN decisions d ON d.id = q.decision_id"
                              " WHERE q.status = 'in_asteptare' AND d.input_json = ? LIMIT 1", (input_json,)).fetchone()
            if not dup:
                con.execute("INSERT INTO review_queue (decision_id, ts) VALUES (?,?)", (did, _now()))
        return did


def audit(limit: int = 200, decision: str | None = None, user: str | None = None) -> list[dict]:
    """Decizia sistemului si, pentru dosarele din zona gri, decizia finala a ofiterului, cine si de ce a decis."""
    q, args = ("SELECT d.id, d.ts, d.username, d.source, d.application_ref, d.model_version, d.pd, d.score, d.grade,"
               " d.decision, q.status AS review_status, q.final_decision, q.reviewer, q.comment AS review_comment,"
               " q.reviewed_ts FROM decisions d LEFT JOIN review_queue q ON q.decision_id = d.id"), []
    cond = []
    if decision:
        cond.append("(d.decision = ? OR q.final_decision = ?)")
        args += [decision, decision]
    if user:
        cond.append("(d.username = ? OR q.reviewer = ?)")
        args += [user, user]
    if cond:
        q += " WHERE " + " AND ".join(cond)
    q += " ORDER BY d.id DESC LIMIT ?"
    args.append(limit)
    with connect() as con:
        return [dict(r) for r in con.execute(q, args)]


def decision_detail(did: int) -> dict | None:
    with connect() as con:
        r = con.execute("SELECT * FROM decisions WHERE id = ?", (did,)).fetchone()
        if not r:
            return None
        d = dict(r)
        d["input"] = json.loads(d.pop("input_json"))
        d["result"] = json.loads(d.pop("result_json"))
        return d


def review_list(status: str | None = "in_asteptare") -> list[dict]:
    q = ("SELECT q.*, d.pd, d.score, d.grade, d.application_ref, d.username AS submitted_by, d.ts AS submitted_ts"
         " FROM review_queue q JOIN decisions d ON d.id = q.decision_id")
    args = []
    if status:
        q += " WHERE q.status = ?"
        args.append(status)
    q += " ORDER BY q.id DESC LIMIT 500"
    with connect() as con:
        return [dict(r) for r in con.execute(q, args)]


def review_resolve(qid: int, reviewer: str, final: str, comment: str) -> str:
    """Rezolva un dosar. Rezultat: "ok", "inexistent", "rezolvat" (deja decis) sau "acelasi_utilizator"
    (principiul celor patru ochi: cine a trimis cererea nu o poate decide)."""
    with connect() as con:
        row = con.execute("SELECT q.status, d.username FROM review_queue q JOIN decisions d ON d.id = q.decision_id"
                          " WHERE q.id = ?", (qid,)).fetchone()
        if not row:
            return "inexistent"
        if row["status"] != "in_asteptare":
            return "rezolvat"
        if row["username"] == reviewer:
            return "acelasi_utilizator"
        cur = con.execute(
            "UPDATE review_queue SET status = 'rezolvat', reviewer = ?, final_decision = ?, comment = ?, reviewed_ts = ?"
            " WHERE id = ? AND status = 'in_asteptare'", (reviewer, final, comment, _now(), qid))
        return "ok" if cur.rowcount == 1 else "rezolvat"


def user_activity() -> list[dict]:
    """Activitatea fiecarui utilizator in platforma: evaluari trimise si dosare rezolvate in coada manuala.
    Granularitate: un rand = un utilizator (sau o cheie API) care a facut cel putin o actiune."""
    sql = """
        WITH sub AS (
            SELECT username, COUNT(*) evaluari,
                   SUM(decision LIKE 'Aprobat%') aprobate, SUM(decision = 'Refuzat') refuzate,
                   SUM(decision = 'Examinare manuala') trimise_examinare, AVG(pd) pd_mediu,
                   MAX(ts) ultima_evaluare
            FROM decisions WHERE username IS NOT NULL GROUP BY username),
        rev AS (
            SELECT reviewer username, COUNT(*) dosare_rezolvate, SUM(final_decision = 'Aprobat') dosare_aprobate,
                   AVG((julianday(reviewed_ts) - julianday(ts)) * 24 * 60) minute_medii_rezolvare,
                   MAX(reviewed_ts) ultima_rezolvare
            FROM review_queue WHERE status = 'rezolvat' GROUP BY reviewer),
        u AS (SELECT username FROM sub UNION SELECT username FROM rev)
        SELECT u.username, COALESCE(us.role, CASE WHEN u.username LIKE 'api:%' THEN 'api' END) role,
               COALESCE(sub.evaluari, 0) evaluari, COALESCE(sub.aprobate, 0) aprobate,
               COALESCE(sub.refuzate, 0) refuzate, COALESCE(sub.trimise_examinare, 0) trimise_examinare,
               sub.pd_mediu, sub.ultima_evaluare, COALESCE(rev.dosare_rezolvate, 0) dosare_rezolvate,
               COALESCE(rev.dosare_aprobate, 0) dosare_aprobate, rev.minute_medii_rezolvare, rev.ultima_rezolvare
        FROM u LEFT JOIN sub USING (username) LEFT JOIN rev USING (username) LEFT JOIN users us USING (username)
        ORDER BY evaluari + dosare_rezolvate DESC"""
    with connect() as con:
        return [dict(r) for r in con.execute(sql)]


def stats() -> dict:
    with connect() as con:
        rows = con.execute("SELECT decision, COUNT(*) n FROM decisions GROUP BY decision").fetchall()
        pending = con.execute("SELECT COUNT(*) FROM review_queue WHERE status = 'in_asteptare'").fetchone()[0]
    return {"by_decision": {r["decision"]: r["n"] for r in rows}, "pending_reviews": pending}
