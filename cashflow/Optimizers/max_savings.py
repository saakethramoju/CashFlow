def max_savings(plan):
    """Everything you own minus everything you owe, on the last date."""
    return plan.cash[-1] + sum(i.worth[-1] for i in plan.items if i.worth is not None)
