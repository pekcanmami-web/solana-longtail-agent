from collections import defaultdict, deque
from dataclasses import dataclass
from statistics import median
import config


@dataclass
class Anomaly:
    coin_id: str
    symbol: str
    price: float
    volume_ratio: float
    price_move_pct: float
    change_1h: float | None
    score: float
    reasons: list


class AnomalyDetector:
    """İki katmanlı tespit:
    1) Durumsuz: API'nin 1s/24s değişimi ve hacim/piyasa değeri oranı (ilk turdan itibaren çalışır)
    2) Durumlu: kayan pencerede hacim ve fiyat medyanından sapma (ısındıktan sonra)
    """

    def __init__(self):
        self.hist = defaultdict(lambda: deque(maxlen=config.HISTORY_LEN))

    def update(self, coins, now):
        anomalies = []
        for c in coins:
            price, vol = c.get("current_price"), c.get("total_volume")
            if not price or not vol:
                continue
            h = self.hist[c["id"]]
            a = self._check(c, h, price, vol)
            if a:
                anomalies.append(a)
            h.append((now, price, vol))
        return sorted(anomalies, key=lambda a: a.score, reverse=True)

    def _check(self, c, h, price, vol):
        reasons, score = [], 0.0

        # Katman 1: durumsuz
        ch1 = c.get("price_change_percentage_1h_in_currency")
        ch24 = c.get("price_change_percentage_24h_in_currency")
        mcap = c.get("market_cap") or 0
        turnover = vol / mcap if mcap else 0
        if ch1 is not None and abs(ch1) >= config.CHANGE_1H_PCT:
            reasons.append(f"1 saatte %{ch1:+.1f}")
            score += abs(ch1) / config.CHANGE_1H_PCT
        if ch24 is not None and abs(ch24) >= config.CHANGE_24H_PCT:
            reasons.append(f"24 saatte %{ch24:+.1f}")
            score += abs(ch24) / config.CHANGE_24H_PCT
        if turnover >= config.TURNOVER_RATIO:
            reasons.append(f"hacim/piyasa değeri oranı {turnover:.2f}")
            score += turnover / config.TURNOVER_RATIO

        # Katman 2: durumlu
        vol_ratio, move = 1.0, 0.0
        if len(h) >= config.MIN_HISTORY:
            base_vol = median(v for _, _, v in h)
            base_price = median(p for _, p, _ in h)
            vol_ratio = vol / base_vol if base_vol else 1.0
            move = (price - base_price) / base_price * 100 if base_price else 0.0
            if vol_ratio >= config.VOLUME_SPIKE_RATIO:
                reasons.append(f"hacim medyanın {vol_ratio:.1f}x katı")
                score += vol_ratio / config.VOLUME_SPIKE_RATIO
            if abs(move) >= config.PRICE_MOVE_PCT:
                reasons.append(f"fiyat pencere medyanından %{move:+.1f} saptı")
                score += abs(move) / config.PRICE_MOVE_PCT

        if not reasons:
            return None
        return Anomaly(c["id"], c["symbol"].upper(), price, vol_ratio, move, ch1, round(score, 2), reasons)
