import json
import sqlite3
import time
import config


def _loads(v, default):
    try:
        return json.loads(v) if v else default
    except (TypeError, ValueError):
        return default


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
        causes TEXT,
        onchain TEXT
    )""")
    cols = {r[1] for r in con.execute("PRAGMA table_info(anomalies)")}
    if "onchain" not in cols:  # eski veritabanlarını yükselt
        con.execute("ALTER TABLE anomalies ADD COLUMN onchain TEXT")
    con.execute("CREATE INDEX IF NOT EXISTS idx_anom_ts ON anomalies(ts DESC)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_anom_coin ON anomalies(coin_id, ts DESC)")
    con.commit()
    return con


def save(con, a, analysis=None, onchain=None):
    analysis = analysis or {}
    con.execute(
        "INSERT INTO anomalies (ts, coin_id, symbol, price, score, change_1h, reasons, risk, summary, causes, onchain) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (time.time(), a.coin_id, a.symbol, a.price, a.score, a.change_1h,
         json.dumps(a.reasons, ensure_ascii=False),
         analysis.get("risk"), analysis.get("summary"),
         json.dumps(analysis.get("causes", []), ensure_ascii=False),
         json.dumps(onchain, ensure_ascii=False) if onchain else None))
    con.commit()


def last_analysis_ts(con, coin_id):
    """Bu token için LLM analizi yapılmış son kaydın zamanı (yoksa 0)."""
    row = con.execute(
        "SELECT MAX(ts) AS t FROM anomalies WHERE coin_id=? AND summary IS NOT NULL", (coin_id,)
    ).fetchone()
    return row["t"] or 0


def _row(r):
    d = dict(r)
    d["reasons"] = _loads(d.get("reasons"), [])
    d["causes"] = _loads(d.get("causes"), [])
    d["onchain"] = _loads(d.get("onchain"), None)
    return d


def recent(con, limit=50):
    rows = con.execute("SELECT * FROM anomalies ORDER BY ts DESC LIMIT ?", (limit,)).fetchall()
    return [_row(r) for r in rows]


def dashboard(con, hours=24, limit=50):
    """Token başına tek satır: en yeni kayıt, ama en son LLM analizi ve onchain verisiyle birleştirilmiş."""
    since = time.time() - hours * 3600
    rows = con.execute(
        "SELECT * FROM anomalies WHERE ts >= ? ORDER BY ts DESC LIMIT 2000", (since,)
    ).fetchall()
    per_coin = {}
    for r in rows:
        d = _row(r)
        cur = per_coin.get(d["coin_id"])
        if cur is None:
            d["hits"] = 1
            d["analysis_ts"] = d["ts"] if d["summary"] else None
            per_coin[d["coin_id"]] = d
            continue
        cur["hits"] += 1
        if not cur["summary"] and d["summary"]:  # eski analizi taşı
            cur["risk"], cur["summary"], cur["causes"] = d["risk"], d["summary"], d["causes"]
            cur["analysis_ts"] = d["ts"]
        if not cur["onchain"] and d["onchain"]:
            cur["onchain"] = d["onchain"]
    out = sorted(per_coin.values(), key=lambda d: d["score"] or 0, reverse=True)
    return out[:limit]
