import os
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("COINGECKO_API_KEY", "")
BASE_URL = os.getenv("COINGECKO_BASE_URL", "https://pro-api.coingecko.com/api/v3")
KEY_HEADER = os.getenv("COINGECKO_KEY_HEADER", "x-cg-pro-api-key")
POLL_SECONDS = int(os.getenv("POLL_SECONDS", "60"))

# "Long tail" tanımı: piyasa değeri bu aralıktaki Solana tokenları
MIN_MCAP = 500_000
MAX_MCAP = 100_000_000
MIN_VOLUME = 20_000  # çok ölü tokenları ele

# Anomali eşikleri
VOLUME_SPIKE_RATIO = 3.0   # hacim, kendi medyanının 3 katından fazlaysa
PRICE_MOVE_PCT = 10.0      # pencere içinde %10+ fiyat hareketi
MIN_HISTORY = 5            # karar için gereken minimum örnek sayısı
HISTORY_LEN = 60           # token başına tutulan snapshot sayısı

# Durumsuz (ısınma gerektirmeyen) eşikler, CoinGecko'nun verdiği alanlara bakar
CHANGE_1H_PCT = 5.0      # son 1 saatte %5+ hareket
CHANGE_24H_PCT = 20.0    # son 24 saatte %20+ hareket
TURNOVER_RATIO = 0.5     # 24s hacim / piyasa değeri >= 0.5

# --- Gün 3-4: alarm filtresi, LLM ve veritabanı ---
MIN_ALERT_SCORE = 4.0          # bunun altındaki anomaliler kaydedilmez
EXCLUDE_SYMBOLS = {"BBSOL", "COINX", "JITOSOL", "MSOL", "BSOL", "JUPSOL", "HSOL", "INF"}  # LST / tokenize varlıklar
LLM_TOP_N = 3                  # her turda en fazla kaç anomali LLM'e gider
ANALYSIS_COOLDOWN = 1800       # aynı token için tekrar analiz bekleme süresi (sn)
DB_PATH = "agent.db"

import os as _os
GROQ_API_KEY = _os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = _os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
ANALYSIS_LANG = _os.getenv("ANALYSIS_LANG", "English")  # jüri için English, istersen Turkish
