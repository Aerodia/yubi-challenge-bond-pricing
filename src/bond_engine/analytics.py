"""Broker-style position analysis and deterministic clean-price yield inversion.

These are valuation tools at a fixed settlement date, not executable quotes.
Position amounts use full-precision valuations before final API rounding.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Context, Decimal, localcontext

from .curve import DiscountCurve
from .domain import BondTerms, PriceResult
from .pricing import (
    _accrued_interest,
    _build_cashflows,
    _flat_yield_discount_times,
    _present_value_flat_yield,
    price_bond,
)
from .schedule import generate_schedule

DEFAULT_SHOCKS = tuple(Decimal(value) for value in ("-100", "-50", "0", "50", "100"))
MAX_TERM_DAYS = 36_600
MAX_FACE_VALUE = Decimal("1000000000000")


@dataclass(frozen=True, slots=True)
class RateScenario:
    shock_basis_points: Decimal
    clean_price: Decimal
    dirty_price: Decimal
    position_pnl: Decimal
    price_change_percent: Decimal


@dataclass(frozen=True, slots=True)
class PositionAnalysis:
    base: PriceResult
    quantity: int
    face_value: Decimal
    clean_value: Decimal
    accrued_interest: Decimal
    settlement_value: Decimal
    dv01: Decimal
    scenarios: tuple[RateScenario, ...]


@dataclass(frozen=True, slots=True)
class YieldSolution:
    yield_percent: Decimal
    iterations: int
    repriced_clean_price: Decimal
    error: Decimal


def validate_workload(terms: BondTerms) -> None:
    """Keep synchronous HTTP analyses bounded while permitting long-dated bonds."""
    if (terms.maturity_date - terms.issue_date).days > MAX_TERM_DAYS:
        raise ValueError("bond term cannot exceed 100 years (36,600 days)")
    if terms.face_value > MAX_FACE_VALUE:
        raise ValueError("face_value cannot exceed 1,000,000,000,000")


def analyze_position(
    terms: BondTerms,
    *,
    quantity: int = 1,
    shocks_basis_points: tuple[Decimal, ...] = DEFAULT_SHOCKS,
    yield_percent: Decimal | None = None,
    curve: DiscountCurve | None = None,
) -> PositionAnalysis:
    """Fully reprice parallel rate shocks; compare dirty values at fixed settlement."""
    validate_workload(terms)
    if isinstance(quantity, bool) or not isinstance(quantity, int) or not 1 <= quantity <= 1_000_000:
        raise ValueError("quantity must be an integer from 1 to 1,000,000")
    if not 1 <= len(shocks_basis_points) <= 21:
        raise ValueError("supply between 1 and 21 rate shocks")
    if any(not value.is_finite() or value.copy_abs() > 1000 for value in shocks_basis_points):
        raise ValueError("rate shocks must be finite and between -1000 and 1000 basis points")
    if len(set(shocks_basis_points)) != len(shocks_basis_points):
        raise ValueError("rate shocks must be unique")
    with localcontext(Context(prec=34)):
        base = price_bond(terms, yield_percent=yield_percent, curve=curve)
        scenarios = []
        for shock in shocks_basis_points:
            if shock == 0:
                shocked = base
            elif curve is not None:
                shocked = price_bond(terms, curve=curve.shifted(shock))
            else:
                shocked = price_bond(terms, yield_percent=yield_percent + shock / Decimal(100))
            change = shocked.dirty_price - base.dirty_price
            scenarios.append(
                RateScenario(
                    shock_basis_points=shock,
                    clean_price=shocked.clean_price,
                    dirty_price=shocked.dirty_price,
                    position_pnl=change * quantity,
                    price_change_percent=change / base.dirty_price * Decimal(100),
                )
            )
        return PositionAnalysis(
            base=base,
            quantity=quantity,
            face_value=terms.face_value * quantity,
            clean_value=base.clean_price * quantity,
            accrued_interest=base.accrued_interest * quantity,
            settlement_value=base.dirty_price * quantity,
            dv01=base.dv01 * quantity,
            scenarios=tuple(scenarios),
        )


def solve_yield(terms: BondTerms, clean_price: Decimal) -> YieldSolution:
    """Invert the positive-cash-flow price function with bounded monotone bisection.

    Search nominal yield in percent from (-100 * frequency + 0.02) to 10,000.
    The lower bound leaves room for the pricing engine's one-bp risk shock.
    Reject a target outside this explicit supported range rather than returning
    a misleading root. Cash flows, accrued interest and schedule are prepared once.
    """
    validate_workload(terms)
    if not clean_price.is_finite() or clean_price <= 0 or clean_price > MAX_FACE_VALUE * 100:
        raise ValueError("clean_price must be finite, positive and at most 100,000,000,000,000")
    with localcontext(Context(prec=34)):
        schedule = generate_schedule(terms)
        cashflows = _build_cashflows(terms, schedule)
        accrued = _accrued_interest(terms, schedule)
        discount_times = _flat_yield_discount_times(terms, schedule, cashflows)

        def clean_at(yield_value: Decimal) -> Decimal:
            return _present_value_flat_yield(
                terms, schedule, cashflows, yield_value, discount_times=discount_times
            ) - accrued

        lower = -Decimal(100 * terms.frequency) + Decimal("0.02")
        upper = Decimal("10000")
        lower_price = clean_at(lower)
        upper_price = clean_at(upper)
        if not upper_price <= clean_price <= lower_price:
            raise ValueError("target price is outside the supported yield search range")
        # Relative tolerance handles large notionals without promising more than
        # the 34-digit kernel can deliver. The minimum is well below API cents.
        tolerance = max(Decimal("1e-12"), abs(clean_price) * Decimal("1e-25"))
        for iteration in range(1, 129):
            candidate = (lower + upper) / Decimal(2)
            repriced = clean_at(candidate)
            error = repriced - clean_price
            if abs(error) <= tolerance:
                return YieldSolution(candidate, iteration, repriced, error)
            if error > 0:
                lower = candidate
            else:
                upper = candidate
        raise ValueError("yield solver did not converge within 128 iterations")
