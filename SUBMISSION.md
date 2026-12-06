# Problem 1 - High-Precision Bond Pricing Engine

**Candidate Name:** Aryan Puri

**Institution & Roll Identifier:** VIT Bhopal University | 23BCY10333

**GitHub Repository Link:** https://github.com/aerodia/yubi-challenge-bond-pricing

**Target Commit Hash:** `5d11a8208de36637d4fe17c28edadb28e4ce8591`

## 1. Problem Definition

Price fixed-rate bonds deterministically from explicit term sheets, day-count fractions, cash-flow schedules and market curves. A broker must also understand settlement cost and rate exposure. Price/quantity demand elasticity is a separate statistical relationship; duration is not demand elasticity.

## 2. Solution Approach with usecase

1. Enter bond terms and quantity; select nominal flat yield or the frozen Treasury curve.
2. Validate conventions, generate future coupon/principal flows, discount them and separate clean price, accrued interest and dirty settlement value.
3. Inspect position DV01, duration, convexity and exact parallel-shock P&L; export cash flows.
4. Invert a supplied clean dollar price to nominal yield or save browser-local comparisons.
5. Supply paired price/quantity observations for descriptive demand estimation.

Fidelity and Interactive Brokers public fixed-income tools informed these workflows. Analysis remains within bond pricing; there is no order execution or account system.

## 3. User Interface Design

The responsive Bondwise dashboard uses legible summary cards, labeled controls, keyboard-accessible tabs, Treasury yields, signed scenario bars and exact-value tables. Loading, validation and stale-result states prevent saving outdated analyses. Cash-flow CSV preserves decimal strings. Saved comparisons retain original inputs locally; the snapshot date and USD units are explicit. All assets ship locally without CDN dependencies.

## 4. System Architecture & Technical Approach

Immutable domain records separate schedules, day counts, calibration, pricing, analytics, demand and HTTP presentation. Six day-count conventions, four coupon frequencies, month-end rolls and short/long front stubs are supported.

Dirty price is the sum of discounted future cash flows; clean price subtracts accrued interest. Flat pricing uses nominal periodic compounding. Treasury par yields are bootstrapped with log-linear discount interpolation and calibration-instrument repricing, refusing extrapolation. Isolated 34-digit Decimal contexts preserve determinism; API amounts use eight-place half-even rounding. DV01 uses central +/-1 bp shocks. Position scenarios fully reprice dirty values at fixed settlement. Yield inversion uses monotone bisection, prepared immutable discount times and at most 128 iterations.

## 5. Invariants, Concurrency & Edge Conditions

271 backend tests cover independent annuity/zero-coupon formulas, clean/dirty parity, single redemption, quantity scaling, monotone rate response, leap dates, front stubs, negative yields, curve calibration/horizons, inversion round trips and concurrent caller-context isolation. Sixty optimization regressions preserve numerical parity. Eight JavaScript tests cover serialization, tenor units, dates, errors, storage, demand and exact CSV export.

Immutable request state prevents shared pricing mutation. API limits bound term length, quantities, shock counts and numeric precision; invalid or unresolvable inputs return 422. Demand fits reject nonfinite, excessive and nonvarying inputs. Extreme zero exponents cannot expand shock output unboundedly.

## 6. Empirical Benchmarks & Performance Metrics

Python 3.13.7 on macOS 27.0.1 arm64, ten logical CPUs, Decimal precision 34: 300 seeded serial valuations varied 1-25-year maturities, all conventions/frequencies, three face amounts and equal flat/curve modes. Median/p95 were 3.2254/64.0255 ms, throughput 89.16/s versus 78.32/s before reuse optimization; the curve-heavy tail remains. These are local microbenchmarks, not service guarantees. Raw measurements and workload are committed.

A clean project-environment `make run`, including pinned dependency/runtime setup, sample evaluation and health, took 19.289 seconds. Docker was unavailable, so no cold container-build claim is made.

The bundled snapshot has 4,232 observations through 2026-12-03. Auxiliary holdout forecast MAE was 0.035147 percentage points versus persistence 0.034241 over 9,317 predictions; forecasts are excluded from pricing.

## 7. Trade-Off Analysis & Scalability Limits

Decimal accuracy and auditable conventions cost CPU. Per-request discount-time reuse and one logarithm per yield avoid repeated work without global cache invalidation. At 10x scale, cash-flow curve discounting and ICMA time preparation dominate. Group shared payment dates, precompute versioned discount factors and use worker processes after profiling. Credit, optionality, holiday calendars and live-feed freshness need separate domain extensions.

## 8. AI Assistance Audit Log (Mandatory)

OpenAI Codex, a GPT-6-based coding agent with focused subagents, assisted implementation, research, tests and review. Generated yield inversion initially returned 24 decimal places while input validation allowed only 18; an exact solve-to-price round-trip test exposed the rejection. Validation now accepts 24 and the regression passes. A generated month-tenor parser also treated 1M as one year; sorting/unit tests corrected it to 1/12 year. Independent review corrected inherited caller-dependent rounding in demand and API formatting. Upstream source and contributions are attributed in README and research notes.
