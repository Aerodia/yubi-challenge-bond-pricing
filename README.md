# Bondwise - High-Precision Bond Pricing Engine

Problem 1 of the Yubi Engineering Campus Challenge. Bondwise adds a broker-style fixed-income analysis workspace to a deterministic bond pricing engine: understand price, settlement cost, cash flows and interest-rate exposure together.

**Candidate:** Aryan Puri · VIT Bhopal University · 23BCY10333

**Repository:** https://github.com/aerodia/yubi-challenge-bond-pricing

## Run with one command

From this repository, with Python 3, `venv`, `make` and an internet connection for the first dependency download:

```sh
make run
```

Open [http://localhost:8000](http://localhost:8000). This command installs the pinned uv 0.8.15 package manager if needed, downloads Python **3.13.7** inside `.tools/`, installs the hashed frozen `uv.lock` into `.runtime/`, evaluates the bundled sample data, then starts the dashboard on loopback. Stop with `Ctrl+C`. Use `PORT=8001 make run` to select another port. Pricing, sample evaluation and tests use the local market snapshot and need no market-data network call. Initial setup needs access to the official Python release and PyPI hosts; download time depends on the connection.

The alternative production container path requires Docker Engine/Desktop and Compose:

```sh
docker compose up --build
```

Both the Python container and uv image are pinned by version **and digest**. Compose binds to `127.0.0.1:8000`, evaluates sample data before serving and includes a health check. This environment had no Docker executable, so local verification used the pinned native runtime; a cold Docker build was not measured here.

## A broker's analysis workflow

1. Load the sample or enter a fixed-rate bond, dates, face value, coupon and quantity. Expand term-sheet conventions for day count, front stub and month-end handling.
2. Choose nominal flat yield or the bootstrapped Treasury curve. Calculate clean price, dirty settlement cost, accrued interest, duration, convexity and position DV01.
3. Explore exact parallel rate-shock P&L, inspect scheduled cash flows and export their eight-decimal API amounts as CSV.
4. Use the yield calculator to invert a **clean USD amount for one bond at the entered face value**. It returns nominal yield compounded at the coupon frequency; it is not a percentage-of-par input or yield-to-worst.
5. Save up to eight local analysis snapshots and compare their original terms and risk. Changes to inputs mark prior results stale and disable save/export until recalculated.
6. Open Demand lab for a descriptive log-log estimate from your own paired price/quantity observations.

The dashboard uses labeled native controls, keyboard tabs, responsive cards, a Treasury curve, signed P&L bars and exact-value tables. Native ES modules, CSS and SVG ship locally; no frontend build, CDN, remote fonts or runtime JavaScript dependencies are required. Broker reference research and provenance are recorded in [docs/RESEARCH.md](docs/RESEARCH.md).

## Mathematical and data semantics

- Immutable term sheets generate annual, semiannual, quarterly or monthly coupon schedules, short/long front stubs and optional month-end preservation.
- Supported day counts: ACT/ACT ISDA, ACT/ACT ICMA, ACT/360, ACT/365F, 30/360 US and 30E/360.
- Present values and contractual amounts use isolated **34-digit Decimal** arithmetic. Outputs are decimal strings; currency is reported to eight places using half-even rounding. Display cards round further for readability, while tooltips and tables retain API amounts.
- `clean = dirty - accrued`; position settlement value is dirty price × quantity. Rate scenarios fully reprice fixed-settlement cash flows; P&L is the change in dirty position value and excludes reinvestment, fees and financing.
- Flat-yield shocks change nominal yield by `bp / 100` percentage points. Treasury shocks shift continuously compounded zero rates by `bp / 10000`. DV01 uses central +/-1 bp differences in the respective basis.
- The frozen official U.S. Treasury snapshot contains **4,232 daily observations, 2010-01-04 through 2026-12-03**. Treasury **par yields** are bootstrapped to discount factors; they are not zero rates. No extrapolation beyond the last node is permitted. Curve settlement cannot predate the snapshot.
- The auxiliary next-observation ridge forecaster is research output. Its chronological holdout does not beat persistence; forecasts never enter pricing. Treasury data contain no transaction quantities, so demand estimates require separate caller data and do not establish causality.

This is a pricing and rate-risk tool. Credit spreads, default risk, tax, business-day calendars, ex-coupon rules, callable/putable structures, executable quotes, live brokerage holdings and order execution are outside scope. Default samples are demonstrations of the generic engine; user terms and unseen valid inputs go through the same math.

## Execution flow and structure

```text
Browser -> FastAPI validation -> immutable BondTerms
                              -> schedule + day-count engine
Frozen Treasury data -> par bootstrap -> DiscountCurve
                              -> Decimal cash-flow valuation + rate risk
                              -> position/scenarios or bounded yield inversion
                              -> decimal-string API -> charts/tables/local comparisons
```

```text
README.md / SUBMISSION.md  Run commands and required <=800-word technical report
Dockerfile / compose.yaml Digest-pinned production runtime and health check
pyproject.toml / uv.lock   Exact direct dependencies and hashed full dependency resolution
src/bond_engine/           Domain, schedules, day counts, curve, pricing, analytics,
                          demand, market ingestion, auxiliary forecast, API and CLI
tests/                    Unit, adversarial, invariant, API and browser-data tests
web/                      Local HTML, CSS, JavaScript modules and SVG charts
data/market/              Frozen public Treasury snapshot and source metadata
data/models/              Auxiliary forecast coefficients and holdout metrics
scripts/                  One-command startup and seeded benchmark
TASKS.md                  Owners, dependencies, acceptance evidence and delivery state
docs/                     Research, benchmark evidence and verification record
```

No upstream Git history was imported. The original implementation came from [saimerit/high-precision-bond-pricing-engine](https://github.com/saimerit/high-precision-bond-pricing-engine), commit `e0bf0036da040d2828d79712030ce061d7b25f1c`; it supplied the core engine, market snapshot, forecaster and 75 tests. No license file was present in that source tree; this repository records its origin without assigning a license to upstream work. New work includes position/scenario analytics, yield inversion, the dashboard, numerical fixes, independent tests and delivery tooling.

## API

Interactive schema and examples: [http://localhost:8000/docs](http://localhost:8000/docs).

| Route | Purpose |
|---|---|
| `GET /api/health` | Service status and snapshot date |
| `GET /api/market/latest` | Par yields, provenance and forecast diagnostics |
| `POST /api/price` | Single-bond valuation and cash flows |
| `POST /api/analyze` | `{bond, quantity, shocks_basis_points}` -> base valuation, position values and scenario P&L |
| `POST /api/yield` | `{bond, clean_price}` -> yield, iterations, repriced clean price and residual |
| `POST /api/elasticity` | `{observations: [{price, quantity}, ...]}` -> descriptive elasticity and R² |

Example single-bond request (rates and amounts are decimal strings):

```json
{
  "issue_date": "2025-12-03",
  "settlement_date": "2026-12-03",
  "maturity_date": "2031-12-03",
  "coupon_rate_percent": "4.25",
  "face_value": "1000",
  "frequency": 2,
  "day_count": "ACT/ACT ICMA",
  "mode": "flat_yield",
  "yield_percent": "4.5"
}
```

Curve mode must omit `yield_percent`. Yield inversion requires `flat_yield` mode and does not need a supplied yield. HTTP workloads are bounded: term <=36,600 days, face <=1e12, quantity <=1,000,000, 1-21 unique shocks within +/-1,000 bp. Inversion uses at most 128 bisections over nominal yield `-100 × frequency + 0.02` through `10,000%`; unattainable targets and unsupported dates/rates return HTTP 422. Central rate-risk shocks must retain positive discount bases. See OpenAPI for decimal precision and minimum values.

Demand inputs accept 3-5,000 observations, price/quantity values from `1e-8` through `1e12`, up to 34 digits and 18 fractional places, with decimal input strings limited to 96 characters. Invalid or numerically unresolvable fits return HTTP 422.

## Test and reproduce measurements

After `make run` has installed the environment (the server may be stopped), with Node.js **24.18.0** installed:

```sh
make test
make demo
make benchmark
```

Backend tests include independent annuity/zero-coupon reference formulas, all conventions/frequencies, leap dates/stubs, redemption, clean/dirty parity, quantity scaling, monotone rate response, calibration, curve bounds, inversion round trips, resource validation and caller-context/concurrency determinism. Node tests cover decimal request serialization, month/year tenors, readable errors, date rolling, corrupt local storage, demand input and exact CSV/formula protection. [docs/VERIFICATION.md](docs/VERIFICATION.md) records actual results and browser flows. GitHub Actions uses pinned action commits, Python 3.13.7, uv 0.8.15, frozen dependency installation and Node 24.18.0.

The seeded benchmark varies maturities 1-25 years, all day counts/frequencies and face amounts across 300 serial valuations, half Treasury and half flat yield. Raw environment, latency distribution and limits are in [docs/benchmark.json](docs/benchmark.json); the pre-optimization measurement is retained separately. This is an engine microbenchmark, not an HTTP throughput or live-market SLA.

Optional explicit data/model refresh, from the repository root:

```sh
.runtime/bin/bond-engine fetch-data --start-year 2010 --end-year 2026
.runtime/bin/bond-engine train-model
```

Refreshing replaces the market snapshot and model and therefore requires a new evaluation and code freeze. Keep the submission branch unchanged after the assignment's stated Sunday 17:00 IST cutoff. Submit the frozen SHA and repository link yourself to the campus coordinator; this project does not contact the coordinator.
