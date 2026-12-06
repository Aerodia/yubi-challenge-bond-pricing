# Scope and engineering roadmap

## Delivered for Problem 1

- Deterministic fixed-rate cash flows, day counts, front stubs and bootstrapped Treasury curves.
- Clean/dirty/accrued amounts, duration, convexity and parallel-shift DV01.
- Position quantity scaling, fully repriced rate scenarios and bounded clean-price yield inversion.
- Broker-inspired responsive analysis, cash-flow export, local comparisons and demand estimation.
- Isolated Decimal arithmetic/formatting and guarded API workloads.
- Reuse of immutable discount times and one logarithm per yield; no shared mutable pricing cache.
- Pinned native/container runtimes, automated backend/component tests and reproducible measurement scripts.

See [TASKS.md](TASKS.md) for delivery dependencies, [docs/VERIFICATION.md](docs/VERIFICATION.md) for measured evidence and [SUBMISSION.md](SUBMISSION.md) for the required technical report.

## Limits and possible future work

At ten times the workload, Decimal per-cash-flow curve evaluation and ICMA time preparation remain CPU bottlenecks. Profile grouped bond batches, reuse discount factors for shared dates per immutable market snapshot, and use separate worker processes before considering compiled kernels. Any cache must have explicit size/version bounds and numerical parity tests.

Business-day calendars, ex-coupon rules, credit curves and callable structures need additional term-sheet models and independent numerical reference tests before implementation. Live feeds require versioned snapshots and freshness policies. These are future extensions, not capabilities of this submission. Brokerage execution, account management and the other four assignment problems remain outside the project.
