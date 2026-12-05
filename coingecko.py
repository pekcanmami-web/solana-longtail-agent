import time
import requests
import config


class CoinGeckoClient:
    def __init__(self):
        if not config.API_KEY:
            raise RuntimeError(".env içinde COINGECKO_API_KEY tanımlı değil")
        self.s = requests.Session()
        self.s.headers.update({config.KEY_HEADER: config.API_KEY, "accept": "application/json"})

    def _get(self, path, params=None, retries=3):
        for i in range(retries):
            r = self.s.get(f"{config.BASE_URL}{path}", params=params, timeout=20)
            if r.status_code == 429:  # rate limit
                time.sleep(2 ** i * 2)
                continue
            r.raise_for_status()
            return r.json()
        raise RuntimeError("CoinGecko rate limit aşıldı")

    def solana_markets(self, pages=2):
        """Solana ekosistemi tokenlarının anlık piyasa verisi (long-tail filtreli)."""
        out = []
        for page in range(1, pages + 1):
            data = self._get("/coins/markets", {
                "vs_currency": "usd",
                "category": "solana-ecosystem",
                "order": "volume_desc",
                "per_page": 250,
                "page": page,
                "price_change_percentage": "1h,24h",
            })
            if not data:
                break
            out.extend(data)
        return [c for c in out if self._is_long_tail(c)]

    @staticmethod
    def _is_long_tail(c):
        mcap = c.get("market_cap") or 0
        vol = c.get("total_volume") or 0
        return config.MIN_MCAP <= mcap <= config.MAX_MCAP and vol >= config.MIN_VOLUME

    def market_chart(self, coin_id, days=1):
        data = self._get(f"/coins/{coin_id}/market_chart", {"vs_currency": "usd", "days": days})
        return {"prices": data.get("prices", []), "volumes": data.get("total_volumes", [])}
