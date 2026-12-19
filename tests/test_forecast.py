import numpy as np

from app.forecast import evaluate, forecast, next_months


def test_next_months_wraps_year():
    assert next_months("2026-11", 3) == ["2026-12", "2027-01", "2027-02"]


def test_forecast_follows_a_steady_trend():
    prices = list(100 * 1.01 ** np.arange(60))  # +1% every month
    predicted = forecast(prices, 3)
    assert len(predicted) == 3
    assert predicted[0] > prices[-1]
    assert abs(predicted[0] / prices[-1] - 1.01) < 0.002


def test_evaluate_returns_both_errors():
    rng = np.random.default_rng(0)
    prices = list(100 * np.exp(np.cumsum(rng.normal(0, 0.03, 120))))
    result = evaluate(prices)
    assert result.model_mape > 0 and result.naive_mape > 0
    assert result.test_months == 24
