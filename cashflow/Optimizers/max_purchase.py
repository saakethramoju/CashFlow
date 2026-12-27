from ..Items import CarPurchase
from .max_savings import max_savings


def max_purchase(plan):
    """The most expensive car you can pay for, then the most savings."""
    price = sum(i.cost for i in plan.items if isinstance(i, CarPurchase))
    return 100 * price + max_savings(plan)
