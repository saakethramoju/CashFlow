import numpy as np

from cashflow import Forecast, Planner
from cashflow.Plugin import Plugin

from .SpendingEstimate import SpendingEstimate
from .StockMarket import RETURNS

TYPICAL = np.random.default_rng(0).normal(0.008, 0.046, 1200)  # about 16% a year of ups and downs


class Predictions(Plugin):
    """Adds the Forecast page. It shows a likely range for your net worth, predicts rates and markets, and
    checks later whether your past plans were right.

    neural_network: one of the methods that compete on Rates and markets. It learns patterns from the past
        of the number you pick, runs on this computer, and is used only when it beats the simpler ones. It
        has no part in your plan
    chronos: one more method for the same contest: a large AI model already trained on many kinds of data. First run
        pip install "chronos-forecasting>=3.0", which needs a few GB. It then downloads about 93 MB
        from Hugging Face once, and your numbers stay on this computer
    """
    label, group = "Predictions", "Get more from your plan"
    where = ("forecast", None, "Open Forecast")
    data_from = "Your History, your transactions, and whatever the rate and market plugins saved."
    updates = "Each time you press a button on Forecast."

    def __init__(self, db, neural_network: bool = True, chronos: bool = False):
        self.setup()

    def status(self):
        n = len(self.series())
        return f"{n} series have enough history to predict." if n else \
            "The net worth range works now. For rates and markets, turn on a plugin that follows them."

    def series(self):
        """{name: (monthly values, first month, unit)} for everything with enough history. Unit is %, $, or empty."""
        found = {}
        for name in [r["name"] for r in self.db.query("SELECT DISTINCT name FROM rates ORDER BY name")]:
            rows = self.db.query("SELECT date, value FROM rates WHERE name = ? ORDER BY date", name)
            unit = "%" if name.startswith("Treasury") or "%" in name else ""
            found[name] = (rows, unit)
        worth = [dict(date=d, value=x["You own"] - x["You owe"]) for d, x in Planner.worth_history(self.db).items()]
        found["My net worth"] = (worth, "$")
        for h in Planner.history(self.db):
            if h["field"] == "balance":
                found.setdefault(f"{h['item']} balance", ([], "$"))[0].append(dict(date=h["time"][:10], value=h["value"]))
        found["My everyday spending"] = ([dict(date=d.isoformat(), value=x) for d, x in
                                          SpendingEstimate(self.db).monthly(months=None).items()], "$")
        monthly = {name: (*by_month(rows), unit) for name, (rows, unit) in found.items() if rows}
        return {name: x for name, x in monthly.items() if len(x[0]) >= 2 * Forecast.SHORTEST}

    def origin(self, name):
        """Where a series comes from, in plain words."""
        if name == "My net worth" or name.endswith(" balance"):
            return "Your own balances, from every time you saved them (see History)."
        if name == "My everyday spending":
            return "The bank transactions you loaded or connected."
        last = self.db.query("SELECT MAX(date) AS last FROM rates WHERE name = ?", name)[0]["last"]
        return ("The US Treasury" if name.startswith("Treasury") else "Dartmouth College's stock market data set"
                if name.startswith("US stock market") else "The Federal Reserve's database") + f", saved through {last}."

    def predict(self, name, months=12):
        values, _, unit = self.series()[name]
        use = {n for n in Forecast.FORECASTERS if (n != "Neural network" or self.neural_network)
               and (n != "Chronos-3" or self.chronos)}
        result = Forecast.predict(values, months, use, growing=not unit and min(values) > 0)
        if min(values) >= 0:  # something never below zero, such as a rate, stays that way
            result |= {k: np.maximum(result[k], 0) for k in ("low", "middle", "high")}
        return result

    def outcomes(self, result):
        """The range for a plan's net worth, and whether real market history was used."""
        market = [r["value"] / 100 for r in
                  self.db.query("SELECT value FROM rates WHERE name = ? ORDER BY date", RETURNS)]
        spending = list(SpendingEstimate(self.db).monthly(months=None).values())
        return Forecast.outcomes(result, market if market else TYPICAL, spending), bool(market), len(spending) >= 3


def by_month(rows):
    """(the last value of every month, the first month), carrying values over months without one."""
    last = {}
    for row in rows:
        year, month = map(int, row["date"][:7].split("-"))
        last[year * 12 + month - 1] = row["value"]
    values, value = [], None
    for month in range(min(last), max(last) + 1):
        value = last.get(month, value)
        values.append(value)
    return values, min(last)
