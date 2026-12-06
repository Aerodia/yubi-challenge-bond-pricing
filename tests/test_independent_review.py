"""Independent closed-form, adversarial, and caller-context review cases."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import date
from decimal import Decimal, Inexact, ROUND_DOWN, ROUND_UP, localcontext

import pytest

from bond_engine.curve import DiscountCurve
from bond_engine.demand import PriceQuantityObservation, estimate_price_elasticity
from bond_engine.domain import BondTerms, CurveNode, DayCountConvention
from bond_engine.pricing import price_bond
from bond_engine.service import decimal_text


def _terms(**changes):
    terms = BondTerms(
        issue_date=date(2024, 2, 29),
        settlement_date=date(2024, 2, 29),
        maturity_date=date(2028, 2, 29),
        coupon_rate_percent=Decimal("3.75"),
        face_value=Decimal("1234.56"),
        frequency=2,
    )
    return replace(terms, **changes)


@pytest.mark.parametrize("frequency", (1, 2, 4, 12))
@pytest.mark.parametrize("yield_percent", ("-2.35", "0", "11.8"))
def test_regular_bond_matches_independent_geometric_series(frequency, yield_percent):
    """An independent annuity formula checks all coupon frequencies/yield signs."""
    terms = _terms(frequency=frequency)
    result = price_bond(terms, yield_percent=Decimal(yield_percent))
    with localcontext() as context:
        context.prec = 50
        periods = 4 * frequency
        coupon = terms.face_value * terms.coupon_rate_percent / (100 * frequency)
        rate = Decimal(yield_percent) / (100 * frequency)
        if rate == 0:
            expected = terms.face_value + periods * coupon
        else:
            discount = (1 + rate) ** -periods
            expected = coupon * (1 - discount) / rate + terms.face_value * discount
        assert abs(result.dirty_price - expected) < Decimal("1e-28")


@pytest.mark.parametrize("day_count", tuple(DayCountConvention))
def test_unseen_bond_size_scaling_and_principal_invariants(day_count):
    terms = _terms(
        issue_date=date(2023, 11, 19),
        settlement_date=date(2025, 5, 17),
        maturity_date=date(2029, 8, 30),
        day_count=day_count,
    )
    one = price_bond(terms, yield_percent=Decimal("5.923"))
    scaled = price_bond(replace(terms, face_value=terms.face_value * 37), yield_percent=Decimal("5.923"))
    for field in ("dirty_price", "clean_price", "accrued_interest", "dv01"):
        assert abs(getattr(scaled, field) - getattr(one, field) * 37) < Decimal("1e-22")
    assert abs(scaled.modified_duration - one.modified_duration) < Decimal("1e-24")
    assert sum(flow.principal for flow in one.cashflows) == terms.face_value
    assert all(flow.payment_date > terms.settlement_date for flow in one.cashflows)
    assert one.cashflows[-1].payment_date == terms.maturity_date


def test_zero_coupon_parallel_curve_shock_matches_exponential_closed_form():
    as_of = date(2024, 2, 29)
    curve = DiscountCurve(
        as_of,
        (
            CurveNode(Decimal(0), Decimal(1)),
            CurveNode(Decimal(10), Decimal("0.7")),
        ),
    )
    terms = _terms(coupon_rate_percent=Decimal(0), settlement_date=date(2025, 7, 11))
    original = price_bond(terms, curve=curve)
    bumped = price_bond(terms, curve=curve.shifted(Decimal("125")))
    with localcontext() as context:
        context.prec = 50
        years_remaining = Decimal((terms.maturity_date - terms.settlement_date).days) / 365
        expected_ratio = (-Decimal("0.0125") * years_remaining).exp()
        assert abs(bumped.dirty_price / original.dirty_price - expected_ratio) < Decimal("1e-31")


def _observations():
    return tuple(
        PriceQuantityObservation(Decimal(price), Decimal(quantity))
        for price, quantity in ((91, 120), (97, 115), (103, 101), (111, 99))
    )


def _elasticity_with_context(settings):
    precision, rounding, trap_inexact = settings
    with localcontext() as context:
        context.prec = precision
        context.rounding = rounding
        context.traps[Inexact] = trap_inexact
        result = estimate_price_elasticity(_observations())
        assert context.prec == precision
        assert context.rounding == rounding
        assert context.traps[Inexact] is trap_inexact
        return result


def test_elasticity_is_independent_of_caller_rounding_precision_and_traps():
    settings = ((12, ROUND_DOWN, False), (50, ROUND_UP, False), (8, ROUND_UP, True))
    values = [_elasticity_with_context(item) for item in settings]
    assert values[0] == values[1] == values[2]


def test_concurrent_elasticity_is_deterministic_under_thread_contexts():
    settings = ((12, ROUND_DOWN, False), (50, ROUND_UP, False), (8, ROUND_UP, True)) * 4
    expected = _elasticity_with_context(settings[0])
    with ThreadPoolExecutor(max_workers=3) as executor:
        assert all(value == expected for value in executor.map(_elasticity_with_context, settings))


def test_elasticity_units_and_observation_order_do_not_change_the_slope():
    original = _observations()
    transformed = tuple(
        PriceQuantityObservation(item.price * 100, item.quantity * 1000)
        for item in reversed(original)
    )
    first = estimate_price_elasticity(original)
    second = estimate_price_elasticity(transformed)
    assert abs(first.price_elasticity - second.price_elasticity) < Decimal("1e-29")
    assert abs(first.r_squared - second.r_squared) < Decimal("1e-29")


def test_constant_quantity_has_zero_slope_and_no_explained_variance():
    values = tuple(PriceQuantityObservation(Decimal(p), Decimal(5)) for p in (1, 2, 3, 4))
    result = estimate_price_elasticity(values)
    assert abs(result.price_elasticity) < Decimal("1e-30")
    assert result.r_squared == 0


def test_identical_price_observations_are_rejected():
    values = tuple(PriceQuantityObservation(Decimal(100), Decimal(q)) for q in (1, 2, 3))
    with pytest.raises(ValueError, match="distinct"):
        estimate_price_elasticity(values)


def test_yield_risk_shock_crossing_discount_domain_is_controlled_rejection():
    """Central DV01 needs both +/-1bp prices to have a positive discount base."""
    with pytest.raises(ValueError, match="yield"):
        price_bond(_terms(), yield_percent=Decimal("-199.995"))


@pytest.mark.parametrize(
    "amount, expected",
    (("12.123456785", "12.12345678"), ("12.123456795", "12.12345680"),
     ("-12.123456785", "-12.12345678"), ("1000000000000000000.125", "1000000000000000000.12500000")),
)
def test_output_uses_explicit_half_even_rounding_under_any_caller_context(amount, expected):
    for rounding in (ROUND_DOWN, ROUND_UP):
        with localcontext() as context:
            context.prec = 8
            context.rounding = rounding
            context.traps[Inexact] = True
            assert decimal_text(Decimal(amount)) == expected
            assert context.prec == 8
            assert context.rounding == rounding
            assert context.traps[Inexact]
