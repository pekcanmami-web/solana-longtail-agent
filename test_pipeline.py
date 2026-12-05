import os, config
config.DB_PATH = "test_agent.db"
import db
from detector import Anomaly
import analyzer

# DB turu
if os.path.exists(config.DB_PATH): os.remove(config.DB_PATH)
con = db.connect()
a = Anomaly("tok", "TOK", 0.01, 1.0, 0.0, 12.0, 6.5, ["1 saatte %+12.0"])
db.save(con, a, {"risk": "high", "summary": "Test", "causes": ["x", "y"]})
db.save(con, a)  # analizsiz kayıt
rows = db.recent(con)
assert len(rows) == 2 and rows[1]["risk"] == "high" and rows[1]["causes"] == ["x", "y"]
assert db.last_analysis_ts(con, "tok") > 0 and db.last_analysis_ts(con, "yok") == 0
print("DB OK")

# Analyzer: anahtar yoksa None, sahte yanıtla parse
assert analyzer.analyze(a, {}) is None
config.GROQ_API_KEY = "fake"
class R:
    ok = True
    def raise_for_status(self): pass
    def json(self): return {"choices": [{"message": {"content": '{"risk":"HIGH","summary":"s","causes":["a","b","c","d"]}'}}]}
analyzer.requests.post = lambda *a, **k: R()
out = analyzer.analyze(a, {"market_cap": 1e6, "total_volume": 5e6})
assert out == {"risk": "high", "summary": "s", "causes": ["a", "b", "c"]}, out
analyzer.requests.post = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("ağ"))
assert analyzer.analyze(a, {}) is None
print("Analyzer OK")
os.remove(config.DB_PATH)
