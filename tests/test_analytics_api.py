"""HTTP contracts, units and validation for the broker analysis workspace."""

from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from bond_engine.api import app

client = TestClient(app)
BOND = {
    "issue_date": "2024-01-02",
    "settlement_date": "2026-12-03",
    "maturity_date": "2031-01-02",
    "coupon_rate_percent": "4.25",
    "face_value": "1000",
    "frequency": 2,
    "mode": "flat_yield",
    "yield_percent": "4.5",
}


@pytest.mark.parametrize("mode", ["flat_yield", "treasury_curve"])
def test_analysis_response_units_and_zero_shock(mode):
    bond = {**BOND, "mode": mode}
    if mode == "treasury_curve":
        bond.pop("yield_percent")
    response = client.post("/api/analyze", json={"bond": bond, "quantity": 10})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["base"]["mode"] == mode
    assert body["position"]["quantity"] == 10
    assert body["position"]["face_value"] == "10000.00000000"
    assert abs(Decimal(body["position"]["settlement_value"]) - Decimal(body["position"]["clean_value"]) - Decimal(body["position"]["accrued_interest"])) <= Decimal("0.00000001")
    assert [Decimal(item["shock_basis_points"]) for item in body["scenarios"]] == [-100, -50, 0, 50, 100]
    assert Decimal(body["scenarios"][2]["position_pnl"]) == 0
    assert "dirty-value" in body["scenario_basis"]


def test_yield_api_round_trip_omits_original_yield_input():
    target = client.post("/api/price", json=BOND).json()["clean_price"]
    bond = {key: value for key, value in BOND.items() if key != "yield_percent"}
    response = client.post("/api/yield", json={"bond": bond, "clean_price": target})
    assert response.status_code == 200, response.text
    result = response.json()
    assert abs(Decimal(result["yield_percent"]) - Decimal("4.5")) < Decimal("1e-8")
    assert result["repriced_clean_price"] == target
    repriced = client.post("/api/price", json={**bond, "yield_percent": result["yield_percent"]})
    assert repriced.status_code == 200
    assert abs(Decimal(repriced.json()["clean_price"]) - Decimal(target)) < Decimal("1e-7")


@pytest.mark.parametrize("patch", [{"quantity": 0}, {"quantity": True}, {"quantity": "2"}, {"quantity": 1_000_001}, {"shocks_basis_points": []}, {"shocks_basis_points": [0] * 22}, {"shocks_basis_points": ["NaN"]}, {"shocks_basis_points": ["1000.00000001"]}, {"shocks_basis_points": [0, 0]}, {"shocks_basis_points": ["1e-999999999"]}, {"unexpected": 1}])
def test_analysis_rejects_invalid_or_unbounded_workloads(patch):
    response = client.post("/api/analyze", json={"bond": BOND, **patch})
    assert response.status_code == 422, response.text


@pytest.mark.parametrize("patch", [{"yield_percent": "Infinity"}, {"face_value": "1e13"}, {"face_value": "1e-1000000000"}, {"coupon_rate_percent": "NaN"}, {"maturity_date": "2200-01-02"}, {"yield_percent": "-199.999"}])
def test_price_api_has_same_numeric_and_workload_protection(patch):
    response = client.post("/api/price", json={**BOND, **patch})
    assert response.status_code == 422, response.text


@pytest.mark.parametrize("patch", [{"clean_price": "NaN"}, {"clean_price": "0"}, {"clean_price": "1e15"}, {"bond": {**BOND, "mode": "treasury_curve"}}])
def test_yield_rejects_invalid_targets_and_curve_mode(patch):
    response = client.post("/api/yield", json={"bond": BOND, "clean_price": "1000", **patch})
    assert response.status_code == 422, response.text


def test_extreme_valid_dates_return_validation_error_not_internal_failure():
    response = client.post("/api/price", json={**BOND, "issue_date": "0001-01-01", "settlement_date": "0001-01-02", "maturity_date": "0001-07-01", "frequency": 1})
    assert response.status_code == 422


def test_custom_shocks_preserve_input_order_and_requested_values():
    response = client.post("/api/analyze", json={"bond": BOND, "shocks_basis_points": [25, 0, -25]})
    assert response.status_code == 200
    assert [Decimal(item["shock_basis_points"]) for item in response.json()["scenarios"]] == [25, 0, -25]


@pytest.mark.parametrize("zero", ["0e-999999999", "0e+999999999"])
def test_zero_shock_exponent_is_canonicalized_before_serialization(zero):
    response = client.post("/api/analyze", json={"bond": BOND, "shocks_basis_points": [zero]})
    assert response.status_code == 200, response.text
    assert response.json()["scenarios"][0]["shock_basis_points"] == "0.00000000"
    assert len(response.content) < 10_000
