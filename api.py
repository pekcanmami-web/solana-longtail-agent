import os
import re
import threading
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

import agent
import config
import db
import state
from coingecko import CoinGeckoClient

BASE = os.path.dirname(os.path.abspath(__file__))
_chart_cache = {}      # (coin_id, days) -> (ts, data)
_client = None
_client_lock = threading.Lock()


@asynccontextmanager
async def lifespan(app):
    if config.API_KEY and os.getenv("DISABLE_AGENT") != "1":
        threading.Thread(target=agent.run_forever, daemon=True).start()
    else:
        print("Ajan başlatılmadı (API anahtarı yok ya da DISABLE_AGENT=1)")
    yield


app = FastAPI(title="Solana Long-Tail Anomaly Agent", lifespan=lifespan)


@app.get("/")
def index():
    return FileResponse(os.path.join(BASE, "static", "index.html"))


@app.get("/api/status")
def status():
    return {**state.status, "poll_seconds": config.POLL_SECONDS, "now": time.time()}


@app.get("/api/anomalies")
def anomalies(hours: int = 24, limit: int = 50):
    hours = max(1, min(hours, 168))
    limit = max(1, min(limit, 100))
    con = db.connect()
    try:
        return db.dashboard(con, hours, limit)
    finally:
        con.close()


@app.get("/api/chart/{coin_id}")
def chart(coin_id: str, days: int = 1):
    global _client
    if not re.fullmatch(r"[a-z0-9._-]{1,100}", coin_id) or days not in (1, 7):
        raise HTTPException(400, "geçersiz parametre")
    key = (coin_id, days)
    hit = _chart_cache.get(key)
    if hit and time.time() - hit[0] < 120:
        return hit[1]
    try:
        with _client_lock:
            if _client is None:
                _client = CoinGeckoClient()
            data = _client.market_chart(coin_id, days)
    except Exception:
        raise HTTPException(502, "CoinGecko verisi alınamadı")
    _chart_cache[key] = (time.time(), data)
    return data


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", "8000")))
