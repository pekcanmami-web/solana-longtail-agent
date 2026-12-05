import os, time
os.environ["DISABLE_AGENT"] = "1"
import config
config.DB_PATH = "test_api.db"
if os.path.exists(config.DB_PATH): os.remove(config.DB_PATH)
import db
from detector import Anomaly
from fastapi.testclient import TestClient
import api

con = db.connect()
a = Anomaly("zaru", "ZARU", 0.05, 1, 0, 12.0, 9.5, ["hacim/piyasa değeri oranı 5.05"])
db.save(con, a, {"risk": "high", "summary": "<b>x</b>", "causes": ["c1"]})
db.save(con, a)                      # daha yeni ama analizsiz kayıt
db.save(con, Anomaly("qi", "QI", 1.0, 1, 0, None, 6.0, ["r"]))

c = TestClient(api.app)
r = c.get("/api/anomalies").json()
assert [x["symbol"] for x in r] == ["ZARU", "QI"], r
assert r[0]["hits"] == 2 and r[0]["risk"] == "high" and r[0]["summary"] == "<b>x</b>"
assert r[1]["risk"] is None
assert c.get("/api/status").json()["poll_seconds"] == config.POLL_SECONDS
assert c.get("/").status_code == 200 and "Chart.js" in c.get("/").text
assert c.get("/api/chart/../etc").status_code in (400, 404)
assert c.get("/api/chart/bad id!").status_code in (400, 404)
assert c.get("/api/chart/zaru?days=30").status_code == 400
api._chart_cache[("zaru", 1)] = (time.time(), {"prices": [[1, 2]], "volumes": [[1, 3]]})
assert c.get("/api/chart/zaru?days=1").json()["prices"] == [[1, 2]]
print("API OK")
os.remove(config.DB_PATH)
