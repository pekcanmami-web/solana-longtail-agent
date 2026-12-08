import os
import config
config.DB_PATH = "test_onchain.db"
if os.path.exists(config.DB_PATH): os.remove(config.DB_PATH)
config.API_KEY = "x"
import db
from coingecko import CoinGeckoClient
from detector import Anomaly

c = CoinGeckoClient()
calls = []
def fake_get(path, params=None, retries=3):
    calls.append(path)
    if path == "/coins/zaru":
        return {"platforms": {"solana": "MINT111"}}
    if path == "/coins/evm":
        return {"platforms": {"ethereum": "0xabc"}}
    if "/onchain/networks/solana/tokens/MINT111/pools" in path:
        return {"data": [
            {"attributes": {"name": "ZARU / SOL", "reserve_in_usd": "50000", "volume_usd": {"h24": "250000"},
                            "pool_created_at": "2026-11-01T00:00:00Z",
                            "transactions": {"h24": {"buys": 120, "sells": 80, "buyers": 60, "sellers": 40}}}},
            {"attributes": {"name": "ZARU / USDC", "reserve_in_usd": "10000", "volume_usd": {"h24": "5000"}}}]}
    raise AssertionError(path)
c._get = fake_get

o = c.onchain_summary("zaru")
assert o["pool_count"] == 2 and o["liquidity_usd"] == 60000 and o["volume_24h_usd"] == 255000, o
assert o["top_pool"] == "ZARU / SOL" and o["buys_24h"] == 120 and o["sellers_24h"] == 40, o
assert c.onchain_summary("evm") is None          # Solana mint'i olmayan token
c.onchain_summary("zaru"); assert calls.count("/coins/zaru") == 1   # mint önbelleği

con = db.connect()
a = Anomaly("zaru", "ZARU", 0.05, 1, 0, 12.0, 9.5, ["x"])
db.save(con, a, {"risk": "high", "summary": "s", "causes": []}, o)
db.save(con, a)  # daha yeni, analizsiz ve onchain'siz
r = db.dashboard(con)[0]
assert r["onchain"]["pool_count"] == 2 and r["summary"] == "s" and r["hits"] == 2
print("ONCHAIN OK")
os.remove(config.DB_PATH)

# Boş havuz yanıtı "veri yok" olmalı, "sıfır havuz" değil
c2 = CoinGeckoClient()
def empty_get(path, params=None, retries=3):
    return {"platforms": {"solana": "M2"}} if path == "/coins/z" else {"data": []}
c2._get = empty_get
assert c2.onchain_summary("z") is None
print("EMPTY POOLS OK")
