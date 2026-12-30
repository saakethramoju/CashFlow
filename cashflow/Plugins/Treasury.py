import re
from datetime import date
from xml.etree import ElementTree

from cashflow.Plugin import Plugin

URL = "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml"


class Treasury(Plugin):
    """Saves the US government's daily interest rates, from 1 month to 30 years, so you can see where
    rates are heading. Savings account rates tend to follow the shortest ones. No account or key needed.

    years: how much history to keep, for charts and predictions
    """
    label, group = "US Treasury rates", "Follow rates and markets"
    where = ("forecast", "Rates and markets", "See the chart")
    data_from = "The US Treasury's website. It is what the government pays to borrow, not what your bank pays you."
    affects = "Nothing by itself. Expected savings rates uses it, if you turn that on."
    refresh, online = 1, "the US Treasury"

    def __init__(self, db, years: int = 10):
        self.setup()

    def update(self):
        year = date.today().year
        for y in range(year - self.years, year + 1):  # past years only once
            if y == year or not self.db.query("SELECT 1 FROM rates WHERE name LIKE 'Treasury%' "
                                              "AND date LIKE ? LIMIT 1", f"{y}%"):
                reply = self.get(URL, params={"data": "daily_treasury_yield_curve", "field_tdr_date_value": y})
                if not reply.ok:
                    raise ValueError(f"The US Treasury site answered with error {reply.status_code}. Try later.")
                self.db.save_rates(self.read_feed(reply.content))
        return self.status()

    def read_feed(self, xml):
        """[(name, date, percent)]"""
        rows = []
        try:
            entries = [e for e in ElementTree.fromstring(xml).iter() if e.tag.endswith("}properties")]
        except ElementTree.ParseError:
            raise ValueError("The US Treasury site sent something unexpected. Try later.") from None
        for entry in entries:
            values = {e.tag.split("}")[1]: e.text for e in entry}
            for tag, value in values.items():
                if value and (found := re.fullmatch(r"BC_(\d+)(MONTH|YEAR)", tag)):
                    n, unit = found.groups()
                    rows.append((f"Treasury {n} {unit.lower()}{'s' * (n != '1')}",
                                 values["NEW_DATE"][:10], float(value)))
        return rows

    def status(self):
        rows = self.db.query("SELECT date, value FROM rates WHERE name = 'Treasury 3 months' "
                             "ORDER BY date DESC LIMIT 1")
        n = self.db.query("SELECT COUNT(DISTINCT date) AS n FROM rates WHERE name LIKE 'Treasury%'")[0]["n"]
        return f"{n:,} days saved. Latest 3-month rate: {rows[0]['value']:.2f}% on {rows[0]['date']}." if rows else ""
