"""Steady, realistic-looking traffic for TrailKart, so Dynatrace has baselines to learn.

    python loadgen.py                       # forever, 2 requests/s against localhost:8001
    python loadgen.py --rps 5 --count 200   # 200 requests then stop

Traffic mix (per request):
  ~33% browse (GET /products)
  the rest are checkouts: 85% good, 7% declined card, 4% out-of-stock, 2% unknown SKU, 2% invalid input
"""

from __future__ import annotations

import argparse
import asyncio
import collections
import os
import random
import time

import httpx

SKUS = ["TK-TENT-2P", "TK-BAG-0C", "TK-STOVE-01", "TK-BOOT-42", "TK-PACK-40"]


def make_order(rng: random.Random) -> dict:
    roll = rng.random()
    items = [{"sku": rng.choice(SKUS), "qty": rng.randint(1, 3)} for _ in range(rng.randint(1, 4))]
    order = {"customer_id": f"cust-{rng.randint(1, 500):03d}", "items": items, "card_last4": "4242"}
    if roll < 0.07:
        order["card_last4"] = "0000"  # always declined
    elif roll < 0.11:
        order["items"] = [{"sku": "TK-LANTERN-01", "qty": 1}]  # always out of stock
    elif roll < 0.13:
        order["items"] = [{"sku": "TK-DOES-NOT-EXIST", "qty": 1}]
    elif roll < 0.15:
        order["card_last4"] = "12ab"  # fails validation (422)
    return order


async def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--url", default=os.getenv("STOREFRONT_URL", "http://localhost:8001"))
    p.add_argument("--rps", type=float, default=float(os.getenv("LOADGEN_RPS", "2")))
    p.add_argument("--count", type=int, default=0, help="stop after N requests (0 = run forever)")
    p.add_argument("--seed", type=int, default=None)
    args = p.parse_args()

    rng = random.Random(args.seed)
    stats: collections.Counter = collections.Counter()
    sent, last_report = 0, time.monotonic()
    async with httpx.AsyncClient(base_url=args.url, timeout=30) as client:
        while not args.count or sent < args.count:
            try:
                if rng.random() < 0.33:
                    r = await client.get("/products")
                else:
                    r = await client.post("/checkout", json=make_order(rng))
                stats[r.status_code] += 1
            except httpx.HTTPError as exc:
                stats[type(exc).__name__] += 1
            sent += 1
            if time.monotonic() - last_report > 30:
                print(f"loadgen: {sent} requests so far, by status: {dict(stats)}", flush=True)
                last_report = time.monotonic()
            await asyncio.sleep(1 / args.rps)
    print(f"loadgen: done, {sent} requests, by status: {dict(stats)}", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
