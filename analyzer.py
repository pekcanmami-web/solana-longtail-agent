import json
import requests
import config

URL = "https://api.groq.com/openai/v1/chat/completions"

SYSTEM = (
    "You are a crypto market analyst specializing in low-liquidity Solana tokens. "
    "You receive CoinGecko-derived metrics for one token that triggered an anomaly detector, "
    "and when available Solana onchain pool data (liquidity, 24h volume, buy/sell counts). "
    "If onchain data is absent from the input, it was simply not available: never infer that the token has no pools or no liquidity from its absence. "
    "Use ONLY the data given; do not invent news, partnerships or events. "
    "Say what the pattern looks like (e.g. pump, dump, volume-driven churn, thin liquidity) "
    "and what is uncertain. This is not financial advice. "
    "Reply with a JSON object with keys: "
    '"risk" (one of "low","medium","high"), '
    '"summary" (max 2 sentences), '
    '"causes" (list of up to 3 short possible explanations framed as hypotheses). '
    f"Write all text in {config.ANALYSIS_LANG}."
)


def analyze(a, coin, onchain=None):
    """Tek bir anomaliyi Groq ile yorumlar. Hata olursa None döner, ajan çalışmaya devam eder."""
    if not config.GROQ_API_KEY:
        return None
    facts = {
        "symbol": a.symbol,
        "price_usd": a.price,
        "market_cap_usd": coin.get("market_cap"),
        "volume_24h_usd": coin.get("total_volume"),
        "turnover_volume_over_mcap": round((coin.get("total_volume") or 0) / (coin.get("market_cap") or 1), 2),
        "change_1h_pct": a.change_1h,
        "change_24h_pct": coin.get("price_change_percentage_24h_in_currency"),
        "detector_score": a.score,
        "triggers": a.reasons,
    }
    if onchain:
        facts["solana_onchain"] = onchain
    try:
        body = {
            "model": config.GROQ_MODEL,
            "temperature": 0.2,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": SYSTEM},
                {"role": "user", "content": json.dumps(facts)},
            ],
        }
        if config.GROQ_MODEL.startswith("openai/gpt-oss"):
            body["reasoning_effort"] = "low"  # hızlı ve ucuz yanıt
        r = requests.post(
            URL,
            headers={"Authorization": f"Bearer {config.GROQ_API_KEY}"},
            json=body,
            timeout=30,
        )
        if not r.ok:
            raise RuntimeError(f"HTTP {r.status_code}: {r.text[:300]}")
        out = json.loads(r.json()["choices"][0]["message"]["content"])
        risk = str(out.get("risk", "")).lower()
        return {
            "risk": risk if risk in ("low", "medium", "high") else "medium",
            "summary": str(out.get("summary", ""))[:500],
            "causes": [str(c)[:200] for c in out.get("causes", [])][:3],
        }
    except Exception as e:
        print(f"  [Groq hatası] {a.symbol}: {e}")
        return None
