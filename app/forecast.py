"""Forecast material prices for the next months with a small machine-learning model.

Model
-----
We do not predict the price directly. We predict the *monthly change* (log return)
from the changes of the previous LAGS months, using Ridge regression (linear
regression with a penalty that keeps the weights small and stable).

    features for month t:  r(t-1), r(t-2), ..., r(t-LAGS)
    target:                r(t)          where r(t) = log(price_t / price_t-1)

To forecast several months, we predict one month, append it, and repeat.

Evaluation
----------
Commodity prices are close to a random walk, so a model is only useful if it beats
the simplest guess: "next month's price = this month's price" (the naive baseline).
`evaluate` holds out the last TEST_MONTHS months, makes one-month-ahead forecasts
for them and reports the mean absolute percentage error (MAPE) of the model and of
the naive baseline. The web page shows both numbers, so nobody has to trust the model blindly.
"""

from dataclasses import dataclass

import numpy as np
from sklearn.linear_model import Ridge

LAGS = 12
TEST_MONTHS = 24
ALPHA = 1.0


@dataclass
class Evaluation:
    model_mape: float
    naive_mape: float
    test_months: int

    @property
    def beats_naive(self) -> bool:
        return self.model_mape < self.naive_mape


def _features(returns: np.ndarray, lags: int = LAGS) -> tuple[np.ndarray, np.ndarray]:
    X = np.array([returns[t - lags : t][::-1] for t in range(lags, len(returns))])
    y = returns[lags:]
    return X, y


def _fit(prices: np.ndarray) -> Ridge:
    returns = np.diff(np.log(prices))
    X, y = _features(returns)
    return Ridge(alpha=ALPHA).fit(X, y)


def forecast(prices: list[float], months: int) -> list[float]:
    """Return `months` predicted future prices, starting after the last known price."""
    values = np.asarray(prices, dtype=float)
    if len(values) < LAGS + 2:
        raise ValueError(f"Need at least {LAGS + 2} months of data, got {len(values)}")
    model = _fit(values)

    returns = list(np.diff(np.log(values)))
    price = values[-1]
    predictions = []
    for _ in range(months):
        latest = np.array(returns[-LAGS:][::-1]).reshape(1, -1)
        next_return = float(model.predict(latest)[0])
        price = price * np.exp(next_return)
        predictions.append(float(price))
        returns.append(next_return)
    return predictions


def evaluate(prices: list[float], test_months: int = TEST_MONTHS) -> Evaluation:
    """Walk-forward test: train on everything before month t, predict month t."""
    values = np.asarray(prices, dtype=float)
    if len(values) < test_months + LAGS + 2:
        raise ValueError("Not enough history to evaluate")

    model_errors, naive_errors = [], []
    for t in range(len(values) - test_months, len(values)):
        history = values[:t]
        predicted = forecast(list(history), 1)[0]
        actual = values[t]
        model_errors.append(abs(predicted - actual) / actual)
        naive_errors.append(abs(history[-1] - actual) / actual)

    return Evaluation(
        model_mape=round(100 * float(np.mean(model_errors)), 2),
        naive_mape=round(100 * float(np.mean(naive_errors)), 2),
        test_months=test_months,
    )


def next_months(last_month: str, count: int) -> list[str]:
    """next_months('2026-11', 2) -> ['2026-12', '2027-01']"""
    year, month = map(int, last_month.split("-"))
    result = []
    for _ in range(count):
        month += 1
        if month > 12:
            year, month = year + 1, 1
        result.append(f"{year:04d}-{month:02d}")
    return result
