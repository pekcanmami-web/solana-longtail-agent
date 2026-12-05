from detector import AnomalyDetector

def coin(price, vol, ch1=None, ch24=None, mcap=10_000_000):
    return {"id": "x", "symbol": "tst", "current_price": price, "total_volume": vol,
            "market_cap": mcap, "price_change_percentage_1h_in_currency": ch1,
            "price_change_percentage_24h_in_currency": ch24}

# Durumsuz: ilk turda yakalanmalı
d = AnomalyDetector()
r = d.update([coin(1.0, 6_000_000, ch1=12, ch24=40)], 0)
assert len(r) == 1 and len(r[0].reasons) == 3, r
print("Durumsuz OK:", r[0].reasons)

# Sakin token: anomali olmamalı
d = AnomalyDetector()
assert d.update([coin(1.0, 100_000, ch1=0.5, ch24=2)], 0) == []

# Durumlu: ısındıktan sonra
d = AnomalyDetector()
for t in range(6):
    d.update([coin(1.0, 100_000, 0, 0)], t)
r = d.update([coin(1.2, 450_000, 0, 0)], 7)
assert len(r) == 1
print("Durumlu OK:", r[0].reasons)
