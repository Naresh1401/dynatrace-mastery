"""Fault injection so you have real problems to find in Dynatrace.

Each service owns one `Chaos` object, exposed at GET/PUT /chaos:

    curl -X PUT localhost:8003/chaos -H 'content-type: application/json' \
         -d '{"latency_ms": 1500, "failure_rate": 0.3}'

* latency_ms      extra delay added to the service's slow step
* failure_rate    0.0-1.0 probability that the slow step fails
* n_plus_one      (checkout only) query the database once per cart item
                  instead of once per order: the classic N+1 pattern
"""

from __future__ import annotations

import asyncio
import random

from pydantic import BaseModel, Field


class ChaosSettings(BaseModel):
    latency_ms: int = Field(default=0, ge=0, le=30_000)
    failure_rate: float = Field(default=0.0, ge=0.0, le=1.0)
    n_plus_one: bool = False


class Chaos:
    def __init__(self, settings: ChaosSettings | None = None, seed: int | None = None):
        self.settings = settings or ChaosSettings()
        self._rng = random.Random(seed)

    def update(self, settings: ChaosSettings) -> ChaosSettings:
        self.settings = settings
        return self.settings

    async def delay(self) -> None:
        if self.settings.latency_ms:
            await asyncio.sleep(self.settings.latency_ms / 1000)

    def should_fail(self) -> bool:
        rate = self.settings.failure_rate
        if rate <= 0:
            return False
        if rate >= 1:
            return True
        return self._rng.random() < rate
