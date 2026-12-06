"""Reproducible varied-workload microbenchmark; no HTTP/network or synthetic latency."""

from __future__ import annotations

import argparse
import json
import os
import platform
import random
import statistics
import sys
from decimal import Decimal
from pathlib import Path
from time import perf_counter_ns

from bond_engine.domain import BondTerms, DayCountConvention
from bond_engine.pricing import price_bond
from bond_engine.schedule import add_months
from bond_engine.service import BondPricingService, default_paths


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--samples", type=int, default=300)
    parser.add_argument("--output", type=Path, default=Path("docs/benchmark.json"))
    args = parser.parse_args()
    if not 20 <= args.samples <= 10000:
        parser.error("samples must be in [20, 10000]")
    service = BondPricingService(*default_paths())
    snapshot = service.snapshot
    rng = random.Random(20261206)
    jobs = []
    for index in range(args.samples):
        years = rng.randint(1, 25)
        terms = BondTerms(
            issue_date=add_months(snapshot.latest.observation_date, -rng.randint(12, 60), preserve_end_of_month=True),
            settlement_date=snapshot.latest.observation_date,
            maturity_date=add_months(snapshot.latest.observation_date, years * 12, preserve_end_of_month=True),
            coupon_rate_percent=Decimal(rng.randint(0, 900)) / 100,
            face_value=Decimal(rng.choice([100, 1000, 1000000])),
            frequency=rng.choice([1, 2, 4, 12]),
            day_count=rng.choice(list(DayCountConvention)),
        )
        kwargs = ({"curve": snapshot.curve} if index % 2 else
                  {"yield_percent": Decimal(rng.randint(-50, 1200)) / 100})
        jobs.append((terms, kwargs))
    for terms, kwargs in jobs[:10]:
        price_bond(terms, **kwargs)
    timings = []
    for terms, kwargs in jobs:
        start = perf_counter_ns()
        result = price_bond(terms, **kwargs)
        timings.append((perf_counter_ns() - start) / 1_000_000)
        assert result.dirty_price > 0
        # Clean+accrued equality is checked at the engine's 34-digit precision by tests.
    ordered = sorted(timings)
    report = {
        "command": "python scripts/benchmark.py --samples " + str(args.samples),
        "seed": 20261206,
        "samples": len(timings),
        "warmup": 10,
        "workload": "50% flat yield / 50% Treasury curve; 1-25Y; all 6 day counts; 1/2/4/12 coupons; face 100/1000/1M; coupon 0-9%; flat yield -0.5-12%",
        "snapshot_date": snapshot.latest.observation_date.isoformat(),
        "decimal_precision": 34,
        "p50_ms": round(statistics.median(timings), 4),
        "p95_ms": round(ordered[int(.95 * (len(ordered) - 1))], 4),
        "mean_ms": round(statistics.mean(timings), 4),
        "stdev_ms": round(statistics.stdev(timings), 4),
        "throughput_per_second": round(len(timings) / (sum(timings) / 1000), 2),
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "logical_cpus": os.cpu_count(),
        "limitations": "Single-process serial engine microbenchmark; workload-dependent, no HTTP/load-test SLA or cold container build measurement.",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
