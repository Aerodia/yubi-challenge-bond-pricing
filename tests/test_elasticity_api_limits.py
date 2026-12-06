"""Adversarial decimal input and finite-output checks for demand analysis."""

from decimal import Decimal, Overflow

from fastapi.testclient import TestClient
import pytest

from bond_engine import api


client = TestClient(api.app)


def _observations():
    return [
        {"price": "1", "quantity": "100"},
        {"price": "2", "quantity": "50"},
        {"price": "4", "quantity": "25"},
    ]


@pytest.mark.parametrize("field", ("price", "quantity"))
@pytest.mark.parametrize(
    "value",
    ("1e10000000", "1e-10000000", "0e10000000", "0e-10000000", "0",
     "-1", "NaN", "Infinity", "1e10000000000000000000000000000",
     "1.1234567890123456789", "9" * 35),
)
def test_unbounded_or_unsupported_decimal_observations_return_422(field, value):
    observations = _observations()
    observations[0][field] = value
    response = client.post("/api/elasticity", json={"observations": observations})
    assert response.status_code == 422, response.text
    # An exponent must not expand into millions of zeroes in validation output.
    assert len(response.content) < 1500


@pytest.mark.parametrize("field", ("price", "quantity"))
def test_excessive_mantissa_is_rejected_before_decimal_parsing(field):
    observations = _observations()
    observations[0][field] = "1." + "2" * 5000
    response = client.post("/api/elasticity", json={"observations": observations})
    assert response.status_code == 422
    assert "96 characters" in response.text


def test_valid_boundary_values_produce_bounded_numeric_strings():
    response = client.post(
        "/api/elasticity",
        json={"observations": [
            {"price": "1e-8", "quantity": "1e12"},
            {"price": "1", "quantity": "1e4"},
            {"price": "1e12", "quantity": "1e-8"},
        ]},
    )
    assert response.status_code == 200, response.text
    result = response.json()
    assert abs(Decimal(result["price_elasticity"]) + 1) < Decimal("1e-9")
    assert result["price_range"] == ["0.00000001", "1000000000000.00000000"]
    assert result["quantity_range"] == ["0.00000001", "1000000000000.00000000"]
    assert len(response.content) < 1200


def test_close_distinct_prices_do_not_generate_unbounded_slope_output():
    response = client.post(
        "/api/elasticity",
        json={"observations": [
            {"price": "999999999999.000000000000000001", "quantity": "1e-8"},
            {"price": "999999999999.000000000000000002", "quantity": "1"},
            {"price": "999999999999.000000000000000003", "quantity": "1e12"},
        ]},
    )
    assert response.status_code == 200, response.text
    assert len(response.json()["price_elasticity"]) < 60
    assert len(response.content) < 1500


def test_decimal_arithmetic_error_is_a_controlled_validation_error(monkeypatch):
    def fail(_observations):
        raise Overflow("deliberate decimal failure")

    monkeypatch.setattr(api, "estimate_price_elasticity", fail)
    response = client.post("/api/elasticity", json={"observations": _observations()})
    assert response.status_code == 422
    assert "supported decimal precision" in response.json()["detail"]


def test_decimal_formatting_error_is_also_a_controlled_validation_error(monkeypatch):
    def fail(_value, _places=8):
        raise Overflow("deliberate output failure")

    monkeypatch.setattr(api, "decimal_text", fail)
    response = client.post("/api/elasticity", json={"observations": _observations()})
    assert response.status_code == 422
    assert "supported decimal precision" in response.json()["detail"]
