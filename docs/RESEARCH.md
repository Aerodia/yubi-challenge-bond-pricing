# Broker workflow research and scope

Reviewed on 6 December 2026. These are product references for interaction design and terminology, not pricing data or endorsements. The app's market data remain the frozen U.S. Treasury snapshot.

| Official source actually read | Relevant observation | Application within Problem 1 |
|---|---|---|
| [Fidelity: Fixed Income Tools & Services](https://www.fidelity.com/fixed-income-bonds/fixed-income-tools-services/overview) | The page describes a Fixed Income Dashboard with holdings analytics and cash-flow reporting, and a Price/Yield Calculator that estimates either yield or price. | Separate clean price, accrued interest and settlement value; cash-flow table/export; position quantity; yield-from-price calculation. |
| [Interactive Brokers: Bonds Marketplace](https://www.interactivebrokers.com/en/trading/products-bonds.php) | The page describes comparing bonds by yield and maturity, defines duration as interest-rate sensitivity, distinguishes accrued interest, and describes price/yield comparison. | Save and compare user-defined valuations; clearly label yield, maturity, duration, DV01 and rate-shock scenarios. No broker inventory or executable quotes are implied. |
| [Fidelity: Fixed Income, Bonds & CDs](https://www.fidelity.com/fixed-income-bonds/overview) | Its risk discussion states that rising rates usually lower bond prices and that longer-term securities are generally more sensitive. | Display exact repricing under user-selected parallel rate shocks and explain the direction of price risk. |

Fidelity's laddering, tax analysis, alerts, advice and account services, and IBKR's execution, issuer universe, credit ratings and yield-to-worst support are outside this pricing challenge. This implementation covers fixed contractual cash flows and interest-rate analysis; it does not claim to support callable securities, live execution, tax advice, live holdings or credit valuation.

The public Schwab bonds page was also requested, but returned an authorization-error document. No product finding is attributed to that response. All findings above came from readable public page content retrieved over HTTPS; no authenticated brokerage account was used.

## Numerical semantics

- Price targets are currency amounts for the entered face value, not a percentage-of-par quote. The UI states the distinction.
- Position settlement value is dirty price times quantity. Scenario PnL is the difference between shocked and base dirty position values at the same settlement date; it excludes realized income, fees and financing.
- Flat-yield shocks change nominal yield by `basis_points / 100` percentage points. Curve shocks shift continuously compounded zero rates by `basis_points / 10000` in decimal units.
- Saved comparisons are browser-local analysis snapshots, not positions held at a brokerage. The benchmark curve is U.S. Treasury par yields bootstrapped to discount factors; it is not an issuer credit curve.
- Demand elasticity uses caller-supplied paired price/quantity observations and is descriptive association. Treasury yields contain no trade-quantity data.

## Source provenance

The starting code was imported from [saimerit/high-precision-bond-pricing-engine](https://github.com/saimerit/high-precision-bond-pricing-engine), commit `e0bf0036da040d2828d79712030ce061d7b25f1c`. The upstream Git metadata were excluded to create the user's independent repository history. No `LICENSE`, `COPYING` or `NOTICE` file was present in the imported tree at that commit. This report records origin and does not assign a license to upstream work. The source already included the deterministic pricing engine, public Treasury snapshot, auxiliary forecaster and 75 passing tests. New work adds broker-focused analytics, the dashboard, independent regressions and release documentation.

## Independent defect diagnosis

The inherited demand estimator used `localcontext()` with only `prec = 34`, which retained caller rounding and traps. For paired observations `(91,120), (97,115), (103,101), (111,99)`, `ROUND_DOWN` produced slope `-1.063850970271886495399044283734802`, whereas `ROUND_UP` produced `-1.063850970271886495399044283734803`; R-squared also differed. A caller trapping `Inexact` could interrupt the calculation. Replacing the inherited context with a fresh `Context(prec=34)` makes identical observations deterministic under different caller settings and concurrent execution. Independent tests cover this defect and retain the caller's context unchanged.

Independent closed-form tests also check geometric-series bond prices across all frequencies and negative/zero/positive yields; unseen terms across every day-count convention; linear scaling of amounts; maturity redemption; and the exact exponential price effect of a parallel zero-rate shock on a zero-coupon bond. Extreme negative nominal yields whose central one-basis-point risk shock crosses the positive-discount-base boundary are rejected with a controlled validation error.

A second review found the API formatter inherited caller rounding: `12.123456789` could serialize as either `12.12345678` or `12.12345679`. Formatting now uses an isolated half-even Decimal context, with tests covering ties, negative values, large position amounts and preserved caller settings. Currency amounts remain strings with eight decimal places; calculations retain full working precision.

The demand endpoint also now bounds each positive price and quantity to `1e-8` through `1e12`, with at most 34 digits, 18 fractional places and 96 characters per input string. This prevents finite but extreme exponents from reaching logarithms or expanding into unbounded fixed-point output. Decimal arithmetic failures in estimation or formatting produce validation errors. Adversarial API tests include extremely small/large exponents, oversized mantissas, valid range endpoints and almost-identical prices.
