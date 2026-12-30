"""Vendor sell prices, for auction deposits.

A listing's deposit is a share of the item's vendor sell price and is lost when the
listing expires or is cancelled, so an item that needs several listings to sell costs
that much more to flip (invest.dips). Blizzard's API has the price but the collector
has fetched most items already, and about 6,500 listed items aren't in it at all, so
prices come from Umbral Market's tooltip API (the "Sell Price" money line), which covers
both. Credit in the footer.

vendor.json maps item id -> copper (0 = no sell price). It is carried forward from the
live site and topped up each run, most-listed items first; vendor_seed.json next to this
file holds 1,131 prices fetched on Dec 11 2026 so the first run has them.
"""
from __future__ import annotations

import json
from pathlib import Path

SEED_PATH = Path(__file__).with_name("vendor_seed.json")

# Umbral's price differs from Wowhead's Forever tooltip for these (checked Dec 29 2026: 233 items near vendor
# price, 225 agreed). Auction prices side with Wowhead: thousands of the 273xxx reagents sit listed at about 50s.
CORRECTIONS = {
    "4390": 125,      # Iron Grenade (Umbral 500)
    "249796": 100,    # Hyjal Berries (150)
    "273125": 5000,   # Lich's Index Finger (25000, as the next five)
    "273127": 5000,   # Golem Heart
    "273128": 5000,   # Maker's Spark
    "273129": 5000,   # Essence of Anarchy
    "273130": 5000,   # Undeath Engine
    "273131": 5000,   # Bottled Screams
}


def from_tooltip(payload: dict) -> int | None:
    """Copper from Umbral's /item/{id}/tooltip answer: the money line, else 0 (no sell price)."""
    if not isinstance(payload, dict) or not isinstance(payload.get("lines"), list):
        return None
    for ln in payload["lines"]:
        if isinstance(ln, dict) and ln.get("k") == "money":
            try:
                return int(ln.get("m") or 0)
            except (TypeError, ValueError):
                return None
    return 0


def with_seed(prev: dict | None, seed_path: Path = SEED_PATH) -> dict:
    out = {}
    try:
        out.update(json.loads(seed_path.read_text()))
    except (OSError, ValueError):
        pass
    out.update(prev or {})
    out.update(CORRECTIONS)
    return out


def todo(prices: dict, latest_items: dict, limit: int) -> list[int]:
    """Items without a price, most units listed first (the ones worth trading)."""
    units = []
    for k, per in latest_items.items():
        if k.isdigit() and k not in prices:
            units.append((sum(p[3] for p in per if p), int(k)))
    units.sort(reverse=True)
    return [i for _, i in units[:limit]]


NEAR = 1.25   # keep price levels up to 25% over the vendor price
JOKE = 5      # avg7 skips points over this many times the median: a few absurd listings (26c food at 25,000g)


def near(prices: dict, histories: list[dict], house_ids: list[int]) -> dict:
    """Listings at, under or a little over what a vendor pays, for F9's Near vendor price list:
    {house: {item or variant key: [[price, units], ...]}}, cheapest first. A suffix variant uses its
    base item's vendor price. Reads the current price levels ("l") in each history entry."""
    out: dict[str, dict] = {str(h): {} for h in house_ids}
    for history in histories:
        for shard in history.values():
            for key, entry in shard.items():
                v = prices.get(key.split(":")[0]) or 0
                if v <= 0:
                    continue
                for h in out:
                    lv = [[l[0], l[1]] for l in (entry.get(h) or {}).get("l") or [] if 0 < l[0] <= v * NEAR]
                    if lv:
                        out[h][key] = lv
    return out


def avg7(entry: dict, hour: int) -> int | None:
    """Average market value over the last 7 days for one house's history entry: hourly points count one
    hour each, daily ones ([day, min, market, units, hours], including the backfill) their hours.
    Points over JOKE times the median are left out."""
    pts = [(p[2], 1) for p in entry.get("h") or [] if hour - 168 < p[0] <= hour]
    pts += [(p[2], p[4] or 1) for p in entry.get("d") or [] if hour // 24 - 7 <= p[0] <= hour // 24]
    pts = sorted((m, w) for m, w in pts if m)
    if not pts:
        return None
    half, seen, median = sum(w for _, w in pts) / 2, 0, 0
    for median, w in pts:
        seen += w
        if seen >= half:
            break
    pts = [(m, w) for m, w in pts if m <= JOKE * median]
    return round(sum(m * w for m, w in pts) / sum(w for _, w in pts))


def near_avg(near_rows: dict, histories: list[dict], hour: int) -> dict:
    """avg7 for every row of near(): {house: {item or variant key: copper}}."""
    out: dict[str, dict] = {h: {} for h in near_rows}
    for history in histories:
        for shard in history.values():
            for key, entry in shard.items():
                for h, rows in near_rows.items():
                    a = avg7(entry.get(h) or {}, hour) if key in rows else None
                    if a is not None:
                        out[h][key] = a
    return out


def fill(prices: dict, ids: list[int], fetch, sleep, delay: float) -> int:
    """fetch(item_id) -> parsed tooltip payload; raises to stop the batch. Returns prices added."""
    got = 0
    for n, i in enumerate(ids):
        if n:
            sleep(delay)
        p = from_tooltip(fetch(i))
        if p is not None:
            prices[str(i)] = p
            got += 1
    return got
