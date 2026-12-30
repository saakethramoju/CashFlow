import numpy as np

from .max_savings import max_savings


def next_best_step(plan):
    """Works down a list: any employer match, loans at or above plan.line, retirement savings up to their
    yearly limits, then the other loans. Whatever is left goes where it earns the most.
    """
    left = np.array([(plan.dates[-1] - day).days / 365 for day in plan.dates])  # sooner counts more
    gaps = np.append(plan.days, 30) / 365
    loans = [i for i in plan.items if i.debt and not getattr(i, "in_full", False)]
    plans = [i for i in plan.items if i.risky and getattr(i, "limit", None) is not None]

    def paid(some):
        return sum((1 + i.rate) * (gaps @ i.worth) for i in some)  # the higher rate first

    steps = [sum(sum(i.matched) for i in plans if getattr(i, "match", 0)),
             paid(i for i in loans if i.rate >= plan.line - 1e-9),
             sum((1 + left) @ -i.flow for i in plans),
             paid(i for i in loans if i.rate < plan.line - 1e-9)]
    return [*steps, max_savings(plan)]
