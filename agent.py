import time
import config
import db
import state
from analyzer import analyze
from coingecko import CoinGeckoClient
from detector import AnomalyDetector


def scan_once(client, det, con):
    coins = [c for c in client.solana_markets()
             if c["symbol"].upper() not in config.EXCLUDE_SYMBOLS | {"TSLA"}
             and not any(k in c.get("name", "").lower() for k in ("tokenized", "xstock"))]
    by_id = {c["id"]: c for c in coins}
    found = [a for a in det.update(coins, time.time()) if a.score >= config.MIN_ALERT_SCORE]
    print(f"[{time.strftime('%H:%M:%S')}] {len(coins)} token tarandı, {len(found)} alarm")

    llm_budget = config.LLM_TOP_N
    for a in found:
        analysis, onchain = None, None
        cooled = time.time() - db.last_analysis_ts(con, a.coin_id) > config.ANALYSIS_COOLDOWN
        if llm_budget > 0 and cooled:
            try:
                onchain = client.onchain_summary(a.coin_id)  # Solana onchain veri (CoinGecko /onchain)
            except Exception as e:
                print(f"  [onchain hatası] {a.symbol}: {e}")
            analysis = analyze(a, by_id[a.coin_id], onchain)
            llm_budget -= 1
        db.save(con, a, analysis, onchain)
        print(f"  {a.symbol:<10} skor={a.score:<5} " + "; ".join(a.reasons))
        if onchain and onchain.get("pool_count"):
            print(f"     onchain: {onchain['pool_count']} pools, liquidity ${onchain['liquidity_usd']:,}, "
                  f"24h buys/sells {onchain['buys_24h']}/{onchain['sells_24h']}")
        if analysis:
            print(f"     -> [{analysis['risk'].upper()}] {analysis['summary']}")
    state.status.update(last_scan=time.time(), tokens=len(coins), alerts=len(found),
                        model=config.GROQ_MODEL if config.GROQ_API_KEY else None, error=None)


def run_forever():
    client, det, con = CoinGeckoClient(), AnomalyDetector(), db.connect()
    print("Ajan başladı. Çıkmak için Ctrl+C")
    while True:
        try:
            scan_once(client, det, con)
        except Exception as e:  # tek bir ağ hatası ajanı düşürmesin
            state.status["error"] = str(e)[:200]
            print(f"[hata] {e}")
        time.sleep(config.POLL_SECONDS)
