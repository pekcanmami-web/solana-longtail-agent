import time
import requests
import config


class CoinGeckoClient:
    def __init__(self):
        if not config.API_KEY:
            raise RuntimeError(".env içinde COINGECKO_API_KEY tanımlı değil")
        self.s = requests.Session()
        self._mints = {}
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

    def solana_mint(self, coin_id):
        """CoinGecko coin id -> Solana mint adresi (yoksa None). Sonuç önbelleğe alınır."""
        if coin_id in self._mints:
            return self._mints[coin_id]
        data = self._get(f"/coins/{coin_id}", {
            "localization": "false", "tickers": "false", "market_data": "false",
            "community_data": "false", "developer_data": "false"})
        mint = (data.get("platforms") or {}).get("solana") or None
        self._mints[coin_id] = mint
        return mint

    def onchain_summary(self, coin_id):
        """Solana onchain havuz verisi (CoinGecko /onchain uçları). Yoksa None."""
        mint = self.solana_mint(coin_id)
        if not mint:
            return None
        data = self._get(f"/onchain/networks/solana/tokens/{mint}/pools", {"page": 1})
        pools = [p.get("attributes") or {} for p in (data.get("data") or [])]
        if not pools:
            return None  # boş yanıt "havuz yok" demek değildir; veri yok sayılır

        def num(x):
            try:
                return float(x)
            except (TypeError, ValueError):
                return 0.0

        top = max(pools, key=lambda a: num(a.get("reserve_in_usd")))
        tx = (top.get("transactions") or {}).get("h24") or {}
        return {
            "mint": mint,
            "pool_count": len(pools),
            "liquidity_usd": round(sum(num(a.get("reserve_in_usd")) for a in pools)),
            "volume_24h_usd": round(sum(num((a.get("volume_usd") or {}).get("h24")) for a in pools)),
            "top_pool": top.get("name"),
            "top_pool_liquidity_usd": round(num(top.get("reserve_in_usd"))),
            "top_pool_created_at": top.get("pool_created_at"),
            "buys_24h": int(num(tx.get("buys"))),
            "sells_24h": int(num(tx.get("sells"))),
            "buyers_24h": int(num(tx.get("buyers"))),
            "sellers_24h": int(num(tx.get("sellers"))),
        }
