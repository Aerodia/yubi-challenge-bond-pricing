# Verification record

Verified 6 December 2026. Scope is Problem 1, fixed-rate bond pricing and interest-rate analysis. The independent source history begins in this repository; upstream origin is recorded in RESEARCH.md.

## Automated checks

- Frozen `uv sync --frozen --extra dev` succeeded under Python 3.13.7 with the release version 0.2.0.
- `make test`: **271 backend tests passed in 2.15 seconds**, plus **8 JavaScript tests passed**. One Starlette/AnyIO deprecation warning; no test failures. This is the final suite after analytics, numeric guards, context fixes and optimization.
- `node --check web/app.js` passed. Python suite includes unit, API, independently formulated numeric references, adversarial/resource, concurrency and optimization parity cases.
- `bond-engine demo` completed on the bundled data. Full output is [evaluation.json](evaluation.json); the 150-valuation 5Y Treasury sample measured median/p95 2.7532/2.8109 ms and 362.5 valuations/s. This narrower sample is distinct from the varied benchmark.
- `scripts/benchmark.py --samples 300`: [benchmark.json](benchmark.json), with pre-optimization results in [benchmark-baseline.json](benchmark-baseline.json). Identical seed and varied workload measured 78.32 -> 89.16 valuations/s and median 4.8316 -> 3.2254 ms; p95 64.5804 -> 64.0255 ms. Single local runs, no confidence interval or HTTP throughput claim.
- Independent optimization review compared 120 seeded complete PriceResults to the pre-change engine and found exact equality. The retained 60 automated parity tests compare prepared-time pricing and yield inversion with original time accumulation across conventions and stub rules.
- A clean temporary copy with no project virtual environments ran `make run`, bootstrapped uv0.8.15 and Python3.13.7, evaluated sample data and reached a real HTTP health check in **19.289 seconds**. [startup.json](startup.json) records the result. System download caches and current network conditions can affect replication.
- Production Dockerfile pins both base images by digest and Compose includes a loopback binding and health check. Docker was not installed on this host; a container build was not executed here. CI validates frozen installation, backend tests, component tests, syntax and demo on Ubuntu.

## Browser integration

The application was exercised through its real browser interface and HTTP server:

| Workflow | Observed result |
|---|---|
| Initial sample | Snapshot 2026-12-03; clean price 988.92 USD for face1,000, quantity10; summary, curve and scenarios render |
| Treasury mode | Recalculation displayed clean price970.59 USD, settlement9,705.92 USD, correct curve basis and snapshot |
| Yield inversion | Target988.92 USD returned4.499937097051619757509533%; repriced988.92000000; 57 iterations; residual about6.4e-13 |
| Comparisons | Saved Treasury analysis with original face/coupon/maturity/quantity; removed it and saw the empty state |
| Demand lab | Pairs(90,120),(100,100),(110,90) returned slope-1.4388, R²0.9846 with descriptive labeling |
| Cash flows / export | Ten future payments, coupon21.25000000, single maturity principal1,000; CSV download preserves the exact strings |
| Invalid dates | Maturity before issue showed the API validation error; prior results became stale and save/export disabled; sample reset recovered |
| Mobile | Final390px layout: document width390px, workspace one364px column, summary two177px columns, sidebar static, inputs16px; screenshot confirmed readable stacked layout |
| Console | No application console errors during the browser workflows |

CSV input/formula protection is automated in the component suite. Browser-local state used for verification was removed through the app. Display cards use two decimals; exact API strings are retained in tables/tooltips and export. The Treasury chart explicitly uses equally spaced labeled tenors.

## Release

Required root structure is present. SUBMISSION.md follows all eight sections and remains under800 words. The frozen target is the tested implementation commit; a subsequent metadata-only commit records that SHA because a commit cannot embed its own hash. No code, dependency, workflow or tested artifact changes after that freeze. GitHub publication and CI results are recorded in TASKS.md when observed. The user handles coordinator submission.

Frozen tested implementation: `5d11a8208de36637d4fe17c28edadb28e4ce8591`. This commit is the new repository root; no upstream Git ancestors are present. The release metadata commit only replaces the target-SHA field and records delivery evidence.

Public repository: https://github.com/Aerodia/yubi-challenge-bond-pricing. The frozen implementation GitHub Actions run [47624710680](https://github.com/Aerodia/yubi-challenge-bond-pricing/actions/runs/47624710680) completed successfully on Ubuntu. Remote `main` was verified at the implementation SHA before the metadata follow-up.
