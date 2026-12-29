"""Predictions, and an honest check of whether they are worth anything.

Several forecasters predict parts of the past they haven't seen. The best one is used only
if it beats assuming that nothing changes, in both the earlier and the later half of that test.
"""
import warnings

import numpy as np

STEADY = "No change"
SHORTEST, TESTS = 12, 8  # months of history before the first test, and the fewest tests that mean anything
COVERED = 0.8  # share of past misses that the shown range covers


# ---- Forecasters: each takes [history, ...] and returns one row of future values for each ----

def no_change(histories, months):
    return np.array([np.full(months, h[-1]) for h in histories])


def average_change(histories, months):
    return np.array([h[-1] + (h[-1] - h[0]) / (len(h) - 1) * np.arange(1, months + 1) for h in histories])


def _statistical(model, **options):
    def forecast(histories, months):
        from statsforecast import models
        rows = []
        for h in histories:
            maker = getattr(models, model)(season_length=12 if len(h) >= 36 else 1, **options)
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                rows.append(maker.forecast(y=h, h=months)["mean"])
        return np.array(rows)
    return forecast


def neural_network(histories, months, past=12):
    """A small network that learns, from each history alone, how the last year's changes lead to the next ones."""
    from sklearn.neural_network import MLPRegressor
    rows = []
    for h in histories:
        changes = np.diff(h)
        size = changes.std() or 1
        starts = range(len(changes) - past - months + 1)
        if len(starts) < past:
            rows.append(np.full(months, h[-1]))
            continue
        seen = np.array([changes[s:s + past] for s in starts]) / size
        after = np.array([np.cumsum(changes[s + past:s + past + months]) for s in starts]) / size
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            guesses = [MLPRegressor(hidden_layer_sizes=(16,), alpha=10, solver="lbfgs", max_iter=200, random_state=seed)
                       .fit(seen, after).predict(changes[-past:][None] / size).reshape(-1) for seed in range(3)]
        rows.append(h[-1] + np.mean(guesses, axis=0) * size)
    return np.array(rows)


def chronos(histories, months, _loaded={}):
    """Amazon's Chronos-3, already trained on many kinds of data. Downloads about 93 MB the first time."""
    if "model" not in _loaded:
        from chronos import BaseChronosPipeline
        _loaded["model"] = BaseChronosPipeline.from_pretrained("amazon/chronos-3-mini", device_map="cpu")
    quantiles, _ = _loaded["model"].predict_quantiles([np.asarray(h, dtype="float32") for h in histories],
                                                      prediction_length=months, quantile_levels=[0.5])
    return np.array([np.asarray(q).reshape(months) for q in quantiles])


FORECASTERS = {STEADY: no_change, "Average change": average_change,
               "Exponential smoothing": _statistical("AutoETS"), "Theta": _statistical("AutoTheta"),
               "ARIMA": _statistical("AutoARIMA", approximation=True), "Neural network": neural_network, "Chronos-3": chronos}


# ---- The contest ----

def predict(values, months=12, use=None, growing=False, tests=24, longest=180):
    """values: one per month, oldest first. growing: compare percentage changes, for prices and indexes.

    Returns the forecast, its likely range, and how every forecaster did.
    """
    values = np.asarray(values, dtype=float)
    data = np.log(values) if growing else values
    months = min(months, max(1, len(data) // 6))
    names = [STEADY, *(n for n in FORECASTERS if n != STEADY and (use is None or n in use))]
    first = max(SHORTEST, len(data) - 180)
    ends = np.arange(first, len(data) - months + 1)
    if len(ends) < TESTS:
        raise ValueError(f"This needs about 2 years of history. It has {len(data)} months.")
    ends = np.unique(np.linspace(ends[0], ends[-1], min(tests, len(ends))).astype(int))
    histories = [data[max(0, end - longest):end] for end in ends]
    truth = np.array([data[end:end + months] for end in ends])

    misses, failed = {}, {}
    for name in names:
        try:
            misses[name] = truth - FORECASTERS[name](histories, months)
        except Exception as problem:  # a missing package or download shouldn't stop the others
            failed[name] = str(problem) or type(problem).__name__
    errors = {name: np.abs(m).mean(axis=1) for name, m in misses.items()}
    half = len(ends) // 2
    better = [name for name, e in errors.items() if name != STEADY
              and e[:half].mean() < errors[STEADY][:half].mean()
              and e[half:].mean() < errors[STEADY][half:].mean()]
    best = min(better, default=STEADY,  # a complicated one has to be at least 2% better than a simple one
               key=lambda name: errors[name].mean() * (1 if name == "Average change" else 1.02))

    middle = FORECASTERS[best]([data[-longest:]], months)[0]
    width = np.maximum.accumulate(np.quantile(np.abs(misses[best]), COVERED, axis=0))
    back = np.exp if growing else (lambda x: x)
    base = errors[STEADY].mean() or 1e-12
    return dict(best=best, middle=back(middle), low=back(middle - width), high=back(middle + width),
                scores={name: float(1 - e.mean() / base) for name, e in errors.items()},
                failed=failed, tests=len(ends), months=months)


# ---- What could happen to your money ----

def outcomes(result, market, spending=(), paths=2000, seed=1):
    """Many possible versions of a plan's net worth: {share of versions below: [value on each plan date]}.

    result: from Planner.solve. market: past monthly returns of investments, 0.01 for 1%.
    spending: past monthly spending, whose ups and downs are repeated at random.
    Your expected return stays the average. History only supplies the ups and downs, a year at a time.
    """
    random, days = np.random.default_rng(seed), result["days"]
    passed = np.array([(d - days[0]).days for d in days]) / (365.25 / 12)
    months = int(np.ceil(passed[-1])) or 1

    def shuffled(changes, block):
        """Random stretches of history, joined up and added together, for each path and plan date."""
        block = min(block, len(changes))
        starts = random.integers(0, len(changes) - block + 1, (paths, months // block + 1))
        monthly = np.asarray(changes)[starts[..., None] + np.arange(block)].reshape(paths, -1)[:, :months]
        total = np.concatenate([np.zeros((paths, 1)), monthly.cumsum(axis=1)], axis=1)
        whole = np.minimum(passed.astype(int), months - 1)
        return total[:, whole] + (total[:, whole + 1] - total[:, whole]) * (passed - whole)

    net = np.tile(np.asarray(result["net"]), (paths, 1))
    growth = np.log1p(np.asarray(market))
    if result["risky"]:
        shocks = np.diff(shuffled(growth - np.log(np.exp(growth).mean()), 12), axis=1)
        for item in result["risky"]:
            worth, steps = np.asarray(item["worth"]), np.exp(np.asarray(item["growth"]))
            added = worth[1:] - worth[:-1] * steps  # what the plan puts in on each date
            now = np.full(paths, worth[0])
            for t in range(len(steps)):
                now = now * steps[t] * np.exp(shocks[:, t]) + added[t]
                net[:, t + 1] += now - worth[t + 1]
    if len(spending) >= 3:
        spending = np.asarray(spending)
        net -= shuffled(spending - spending.mean(), 1)
    return {share: [float(x) for x in np.quantile(net, share, axis=0)] for share in (0.1, 0.25, 0.5, 0.75, 0.9)}
