"""Independent financial invariants for position analysis and yield inversion."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import date
from decimal import Context, Decimal, ROUND_DOWN, ROUND_UP, localcontext

import pytest

from bond_engine.analytics import analyze_position, solve_yield
from bond_engine.curve import DiscountCurve
from bond_engine.domain import BondTerms, CurveNode, DayCountConvention, StubRule
from bond_engine.pricing import price_bond


@pytest.fixture
def terms():
    return BondTerms(
        issue_date=date(2024, 1, 2),
        settlement_date=date(2026, 12, 3),
        maturity_date=date(2031, 1, 2),
        coupon_rate_percent=Decimal("4.25"),
        face_value=Decimal("1000"),
    )


def test_position_values_scale_without_rounding_and_zero_shock_is_identical(terms):
    result = analyze_position(terms, quantity=17, yield_percent=Decimal("4.5"))
    with localcontext(Context(prec=34)):
        assert result.face_value == terms.face_value * 17
        assert result.clean_value == result.base.clean_price * 17
        assert result.accrued_interest == result.base.accrued_interest * 17
        assert result.settlement_value == result.base.dirty_price * 17
        assert result.dv01 == result.base.dv01 * 17
        assert abs(result.clean_value + result.accrued_interest - result.settlement_value) < Decimal("1e-28")
    zero = next(item for item in result.scenarios if item.shock_basis_points == 0)
    assert zero.clean_price == result.base.clean_price
    assert zero.dirty_price == result.base.dirty_price
    assert zero.position_pnl == zero.price_change_percent == 0
    assert all(a.dirty_price > b.dirty_price for a, b in zip(result.scenarios, result.scenarios[1:]))


def test_flat_scenarios_use_basis_points_and_full_repricing(terms):
    result = analyze_position(terms, quantity=25, yield_percent=Decimal("4.5"))
    up = result.scenarios[-1]
    independently_repriced = price_bond(terms, yield_percent=Decimal("5.5"))
    assert up.clean_price == independently_repriced.clean_price
    with localcontext(Context(prec=34)):
        assert up.position_pnl == (independently_repriced.dirty_price - result.base.dirty_price) * 25
        assert abs(up.price_change_percent - (independently_repriced.dirty_price / result.base.dirty_price - 1) * 100) < Decimal("1e-30")


def test_curve_scenarios_shift_continuous_zero_curve_without_mutation(terms):
    curve = DiscountCurve(date(2026, 12, 3), (CurveNode(Decimal(0), Decimal(1)), CurveNode(Decimal(10), Decimal("0.65"))))
    original = curve.nodes
    result = analyze_position(terms, quantity=10, curve=curve)
    repriced = price_bond(terms, curve=curve.shifted(Decimal("100")))
    assert result.scenarios[-1].dirty_price == repriced.dirty_price
    assert curve.nodes == original
    assert result.scenarios[0].position_pnl > 0 > result.scenarios[-1].position_pnl


@pytest.mark.parametrize("frequency", [1, 2, 4, 12])
@pytest.mark.parametrize("yield_value", ["-1.25", "0", "4.75", "13.5"])
def test_yield_round_trip_over_frequencies_and_negative_rates(terms, frequency, yield_value):
    terms = replace(terms, frequency=frequency)
    target = price_bond(terms, yield_percent=Decimal(yield_value)).clean_price
    result = solve_yield(terms, target)
    assert abs(result.yield_percent - Decimal(yield_value)) < Decimal("1e-10")
    assert abs(result.repriced_clean_price - target) < Decimal("1e-11")
    assert 1 <= result.iterations <= 128


@pytest.mark.parametrize("convention", list(DayCountConvention))
@pytest.mark.parametrize("stub", list(StubRule))
def test_yield_inversion_uses_same_accrual_and_stub_conventions(terms, convention, stub):
    terms = replace(terms, issue_date=date(2024, 3, 17), day_count=convention, stub_rule=stub)
    target = price_bond(terms, yield_percent=Decimal("6.12345")).clean_price
    result = solve_yield(terms, target)
    assert abs(result.yield_percent - Decimal("6.12345")) < Decimal("1e-10")


def test_zero_coupon_near_maturity_yield_inversion(terms):
    terms = replace(terms, coupon_rate_percent=Decimal(0), settlement_date=date(2031, 1, 1))
    target = price_bond(terms, yield_percent=Decimal("4.5")).clean_price
    result = solve_yield(terms, target)
    assert abs(result.yield_percent - Decimal("4.5")) < Decimal("1e-8")


def _under_context(terms, precision, rounding):
    with localcontext() as ctx:
        ctx.prec = precision
        ctx.rounding = rounding
        analysis = analyze_position(terms, quantity=21, yield_percent=Decimal("4.5"))
        inversion = solve_yield(terms, Decimal("990.12345678"))
        return analysis, inversion


def test_analytics_ignore_caller_decimal_precision_and_are_concurrent(terms):
    settings = [(6, ROUND_DOWN), (12, ROUND_UP), (45, ROUND_DOWN)] * 3
    expected = _under_context(terms, 34, ROUND_DOWN)
    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(lambda args: _under_context(terms, *args), settings))
    assert all(result == expected for result in results)


@pytest.mark.parametrize("quantity", [0, -1, 1_000_001, Decimal("1.5"), True])
def test_invalid_position_quantity_is_rejected(terms, quantity):
    with pytest.raises(ValueError, match="quantity"):
        analyze_position(terms, quantity=quantity, yield_percent=Decimal("4"))


@pytest.mark.parametrize("shocks", [(), (Decimal(0),) * 22, (Decimal("NaN"),), (Decimal("1001"),), (Decimal(0), Decimal(0))])
def test_invalid_shock_sets_are_rejected(terms, shocks):
    with pytest.raises(ValueError, match="shocks|rate shock"):
        analyze_position(terms, shocks_basis_points=shocks, yield_percent=Decimal("4"))


def test_shock_limit_is_not_rounded_by_callers_decimal_context(terms):
    with localcontext() as ctx:
        ctx.prec = 6
        ctx.rounding = ROUND_DOWN
        with pytest.raises(ValueError, match="between"):
            analyze_position(terms, yield_percent=Decimal("4"), shocks_basis_points=(Decimal("1000.00000001"),))


@pytest.mark.parametrize("target", ["0", "-1", "NaN", "Infinity", "1e15"])
def test_invalid_yield_targets_are_rejected(terms, target):
    with pytest.raises(ValueError, match="clean_price"):
        solve_yield(terms, Decimal(target))


def test_unattainable_yield_target_returns_explicit_error(terms):
    terms = replace(terms, maturity_date=date(2027, 1, 2), settlement_date=date(2027, 1, 1), coupon_rate_percent=Decimal(0))
    with pytest.raises(ValueError, match="search range"):
        solve_yield(terms, Decimal("1"))


def test_workload_limits_apply_to_direct_analytics(terms):
    with pytest.raises(ValueError, match="100 years"):
        analyze_position(replace(terms, maturity_date=date(2200, 1, 1)), yield_percent=Decimal("4"))
    with pytest.raises(ValueError, match="face_value"):
        solve_yield(replace(terms, face_value=Decimal("1e13")), Decimal("100"))
