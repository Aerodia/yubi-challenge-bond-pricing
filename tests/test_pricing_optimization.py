"""Exact parity with the original per-flow valuation order after time reuse."""

from datetime import date
from decimal import Context, Decimal, localcontext

import pytest

from bond_engine.analytics import solve_yield
from bond_engine.daycount import year_fraction
from bond_engine.domain import BondTerms, DayCountConvention, StubRule
from bond_engine.pricing import _accrued_interest, _build_cashflows, _coupon_fraction, price_bond
from bond_engine.schedule import generate_schedule


def _original_per_flow_pv(terms, schedule, cashflows, yield_percent):
    """Reference prior calculation: recompute every time and logarithm per flow.

    Time accumulation is kept separate from the optimized prepared-time helper.
    Coupon/stub fractions use the unchanged domain convention primitive.
    """
    periodic_base = Decimal(1) + yield_percent / Decimal(100 * terms.frequency)
    total = Decimal(0)
    for flow in cashflows:
        if terms.day_count != DayCountConvention.ACT_ACT_ICMA:
            time = year_fraction(terms.settlement_date, flow.payment_date, terms.day_count)
        else:
            time = Decimal(0)
            for period in schedule:
                start = max(terms.settlement_date, period.start)
                end = min(flow.payment_date, period.end)
                if start < end:
                    time += _coupon_fraction(terms, period, start, end)
        exponent = -Decimal(terms.frequency) * time
        total += flow.amount * (periodic_base.ln() * exponent).exp()
    return total


def _terms(day_count, stub, frequency, end_of_month=True):
    return BondTerms(
        issue_date=date(2024, 11, 15),
        settlement_date=date(2024, 12, 15),
        maturity_date=date(2029, 8, 30),
        coupon_rate_percent=Decimal("5.987654321098765432109876543"),
        face_value=Decimal("1000000.123456789123456789"),
        frequency=frequency,
        day_count=day_count,
        stub_rule=stub,
        end_of_month=end_of_month,
    )


@pytest.mark.parametrize("day_count", list(DayCountConvention))
@pytest.mark.parametrize("stub", list(StubRule))
@pytest.mark.parametrize("frequency", [1, 2, 4, 12])
def test_optimized_price_and_all_risk_metrics_match_original_exactly(day_count, stub, frequency):
    terms = _terms(day_count, stub, frequency, end_of_month=frequency in (1, 4))
    yield_value = Decimal("-0.123456789123456789")
    result = price_bond(terms, yield_percent=yield_value)
    with localcontext(Context(prec=34)):
        schedule = generate_schedule(terms)
        cashflows = _build_cashflows(terms, schedule)
        dirty = _original_per_flow_pv(terms, schedule, cashflows, yield_value)
        down = _original_per_flow_pv(terms, schedule, cashflows, yield_value - Decimal("0.01"))
        up = _original_per_flow_pv(terms, schedule, cashflows, yield_value + Decimal("0.01"))
        accrued = _accrued_interest(terms, schedule)
        assert result.dirty_price == dirty
        assert result.clean_price == dirty - accrued
        assert result.dv01 == (down - up) / Decimal(2)
        assert result.modified_duration == (down - up) / (Decimal(2) * dirty * Decimal("0.0001"))
        assert result.convexity == (down + up - Decimal(2) * dirty) / (dirty * Decimal("0.0001") ** 2)


@pytest.mark.parametrize("day_count", list(DayCountConvention))
@pytest.mark.parametrize("stub", list(StubRule))
def test_solver_retains_full_precision_against_original_cashflow_calculation(day_count, stub):
    terms = _terms(day_count, stub, 4)
    with localcontext(Context(prec=34)):
        schedule = generate_schedule(terms)
        cashflows = _build_cashflows(terms, schedule)
        accrued = _accrued_interest(terms, schedule)
        target = _original_per_flow_pv(
            terms, schedule, cashflows, Decimal("6.123456789123456789123456")
        ) - accrued
        solution = solve_yield(terms, target)
        reference_reprice = _original_per_flow_pv(
            terms, schedule, cashflows, solution.yield_percent
        ) - accrued
        assert solution.repriced_clean_price == reference_reprice
        assert solution.error == reference_reprice - target
        assert abs(solution.error) <= Decimal("1e-12")
        assert price_bond(terms, yield_percent=solution.yield_percent).clean_price == reference_reprice
