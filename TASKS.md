# Delivery task tracker

Scope: Problem 1 - High-Precision Bond Pricing Engine. Broker-inspired analysis only; no execution, accounts, or unrelated trading systems.

| ID | Work package | Owner | Dependencies | State | Acceptance evidence |
|---|---|---|---|---|---|
| T01 | Import source without upstream Git history; inspect PDF | Lead | - | Complete | Upstream e0bf0036da040d2828d79712030ce061d7b25f1c; requirements below |
| T02 | Confirm submission identity and GitHub destination | Lead/user | T01 | Complete | Aryan Puri; VIT Bhopal University; 23BCY10333; aerodia/yubi-challenge-bond-pricing; public |
| T03 | Position analytics, yield inversion, scenario API and tests | Backend agent | T01 | Complete | Analytics, inversion, finite/resource limits; full suite 271 backend tests |
| T04 | Responsive broker analysis dashboard and component tests | UI agent | T01, agreed API contract | Complete | Dashboard, charts, demand, comparisons and exact CSV; 8 JS tests, browser flows pass |
| T05 | Independent domain review, regressions, reference research | Quality agent | T01 | Complete | Baseline75; context/elasticity regressions; official Fidelity/IBKR research |
| T06 | Reproducible runtime, benchmark and one-command run | Lead | T01; final metrics depend T03/T05 | Complete | Python3.13.7 frozen install; clean startup19.289s; varied89.16 valuations/s |
| T07 | README, <=800-word SUBMISSION, provenance, audit log | Lead | T02-T06 | Complete | 712 words, eight sections, actual benchmarks, candidate details and provenance; SHA filled after freeze |
| T08 | Full suite, UI browser checks, integration review | Lead + agents | T03-T07 | Complete | 271 backend +8 JS pass; desktop/browser workflows;390px mobile measured without overflow |
| T09 | Fresh Git history, publish, verify remote and frozen SHA | Lead | T08 | Complete | Public https://github.com/Aerodia/yubi-challenge-bond-pricing; frozen5d11a8208de36637d4fe17c28edadb28e4ce8591; initial GitHub Actions passed |

## Collaboration and ownership

Maximum three focused agents plus the lead. Backend owns `src/bond_engine/analytics.py`, `api.py` and its new tests. UI owns `web/` and JS component tests. Quality owns independent regression tests and `docs/RESEARCH.md`; coordinate domain edits with lead. Lead owns packaging, task tracker, benchmark/release scripts and submission docs. No agent commits or pushes. Dependency gates are reviewed by the lead.

## Assignment acceptance checklist

- Preserve root `README.md`, `SUBMISSION.md`, `Dockerfile`, `src/`, `tests/` and pinned lockfile.
- Single command builds and evaluates sample data and starts UI; measure under three minutes when feasible.
- Deterministic Decimal valuation; day counts, schedules, market curve, demand elasticity; adversarial/out-of-sample tests.
- Submission has candidate, institution/roll, repository, target commit and eight required sections; <=800 words.
- Record AI assistance and a diagnosed/corrected defect; report actual benchmark environment and limits.
- Do not send the submission to a campus coordinator; user receives link and frozen SHA.
- PDF states Sunday 17:00 IST cutoff. No backdated commits. Publish before the applicable cutoff and report limitations honestly.

## Shared feature contract

- Existing `POST /api/price`, `POST /api/elasticity`, `GET /api/market/latest` retained.
- `POST /api/analyze`: `{bond: PriceRequest, quantity: integer, shocks_basis_points: decimal[]}`. Response `{base: existing price response, position: {quantity, face_value, clean_value, accrued_interest, settlement_value, dv01}, scenarios: [{shock_basis_points, clean_price, dirty_price, position_pnl, price_change_percent}]}`. Default shocks -100,-50,0,50,100. PnL measured on dirty value at fixed settlement. Curve shocks in bp; flat yield shift bp/100 percentage points.
- `POST /api/yield`: `{bond: PriceRequest, clean_price: decimal}`. Flat-yield mode only; yield field may be omitted for inversion. Response `{yield_percent, iterations, repriced_clean_price, error}`. Target price is currency amount for one bond's supplied face value.
- Display USD/local Treasury snapshot semantics honestly. Saved comparisons are local browser analysis snapshots. No live execution claims.

## Delivery evidence

- New root implementation commit: `5d11a8208de36637d4fe17c28edadb28e4ce8591`; no upstream Git ancestors.
- Public repository: https://github.com/Aerodia/yubi-challenge-bond-pricing; `main` remote verified.
- Frozen implementation CI succeeded: https://github.com/Aerodia/yubi-challenge-bond-pricing/actions/runs/47624710680 (Ubuntu, Python3.13.7, Node24.18.0).
- Release metadata follow-up only records frozen SHA and delivery evidence in SUBMISSION.md, TASKS.md and docs/VERIFICATION.md.
- Submission profile confirmed by user. Write-up712words; eight sections. No coordinator message sent.
- Native startup19.289s; Docker unavailable, disclosed. Final local271backend +8component tests pass.
