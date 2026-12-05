import json
import sqlite3
import time
import config


def connect():
    con = sqlite3.connect(config.DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("""CREATE TABLE IF NOT EXISTS anomalies (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ts REAL NOT NULL,
        coin_id TEXT NOT NULL,
        symbol TEXT NOT NULL,
        price REAL,
        score REAL,
        change_1h REAL,
        reasons TEXT,
        risk TEXT,
        summary TEXT,
        causes TEXT
    )""")
    con.execute("CREATE INDEX IF NOT EXISTS idx_anom_ts ON anomalies(ts DESC)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_anom_coin ON anomalies(coin_id, ts DESC)")
    con.commit()
    return con


def save(con, a, analysis=None):
    analysis = analysis or {}
    con.execute(
        "INSERT INTO anomalies (ts, coin_id, symbol, price, score, change_1h, reasons, risk, summary, causes) "
        "VALUES (?,?,?,?,?,?,?,?,?,?)",
        (time.time(), a.coin_id, a.symbol, a.price, a.score, a.change_1h,
         json.dumps(a.reasons, ensure_ascii=False),
         analysis.get("risk"), analysis.get("summary"),
         json.dumps(analysis.get("causes", []), ensure_ascii=False)))
    con.commit()


def last_analysis_ts(con, coin_id):
    """Bu token için LLM analizi yapılmış son kaydın zamanı (yoksa 0)."""
    row = con.execute(
        "SELECT MAX(ts) AS t FROM anomalies WHERE coin_id=? AND summary IS NOT NULL", (coin_id,)
    ).fetchone()
    return row["t"] or 0


def recent(con, limit=50):
    rows = con.execute("SELECT * FROM anomalies ORDER BY ts DESC LIMIT ?", (limit,)).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["reasons"] = json.loads(d["reasons"] or "[]")
        d["causes"] = json.loads(d["causes"] or "[]")
        out.append(d)
    return out


def dashboard(con, hours=24, limit=50):
    """Token başına tek satır: en yeni kayıt, ama en son LLM analiziyle birleştirilmiş. Skora göre sıralı."""
    since = time.time() - hours * 3600
    rows = con.execute(
        "SELECT * FROM anomalies WHERE ts >= ? ORDER BY ts DESC LIMIT 2000", (since,)
    ).fetchall()
    per_coin = {}
    for r in rows:
        d = dict(r)
        d["reasons"] = json.loads(d["reasons"] or "[]")
        d["causes"] = json.loads(d["causes"] or "[]")
        cur = per_coin.get(d["coin_id"])
        if cur is None:
            d["hits"] = 1
            per_coin[d["coin_id"]] = d
        else:
            cur["hits"] += 1
            if not cur["summary"] and d["summary"]:  # eski analizi taşı
                cur["risk"], cur["summary"], cur["causes"] = d["risk"], d["summary"], d["causes"]
                cur["analysis_ts"] = d["ts"]
    out = sorted(per_coin.values(), key=lambda d: d["score"] or 0, reverse=True)
    return out[:limit]
