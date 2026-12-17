"""Run one TrailKart service as its own process.

    python -m trailkart.serve payments   --port 8003
    python -m trailkart.serve checkout   --port 8002   (PAYMENTS_URL, default http://localhost:8003)
    python -m trailkart.serve storefront --port 8001   (CHECKOUT_URL, default http://localhost:8002)

Telemetry goes wherever the standard OTEL_EXPORTER_OTLP_* variables point
(see .env.example), or to stdout with TRAILKART_CONSOLE=1.
"""

from __future__ import annotations

import argparse
import os

import uvicorn

from . import checkout, payments, storefront
from .telemetry import build_telemetry

DEFAULT_PORTS = {"storefront": 8001, "checkout": 8002, "payments": 8003}


def build(service: str):
    telemetry = build_telemetry(service)
    if service == "payments":
        return payments.create_app(telemetry)
    if service == "checkout":
        return checkout.create_app(telemetry, payments_url=os.getenv("PAYMENTS_URL", "http://localhost:8003"))
    return storefront.create_app(telemetry, checkout_url=os.getenv("CHECKOUT_URL", "http://localhost:8002"))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("service", choices=sorted(DEFAULT_PORTS))
    parser.add_argument("--host", default=os.getenv("HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int)
    args = parser.parse_args()
    uvicorn.run(build(args.service), host=args.host, port=args.port or DEFAULT_PORTS[args.service], log_level="warning")


if __name__ == "__main__":
    main()
