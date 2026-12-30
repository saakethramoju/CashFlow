from datetime import date

from cashflow.Item import Secret
from cashflow.Plugin import Plugin

URL = "https://api.stlouisfed.org/fred/series"


class FRED(Plugin):
    """Saves any rates, prices, or market indexes you choose from the Federal Reserve's free database, to
    chart and predict. Most people can skip it, because US Treasury rates covers the basics.

    key: free, from fredaccount.stlouisfed.org/apikeys
    series: the codes to follow, separated by commas. The defaults are the Fed's rate,
        the average savings account rate, consumer prices, and the S&P 500
    """
    label, group = "FRED economic data", "Follow rates and markets"
    where = ("forecast", "Rates and markets", "See the chart")
    data_from = "The Federal Reserve's public database."
    refresh, online = 1, "the Federal Reserve Bank of St. Louis"
    notice = ("This product uses the FRED® API but is not endorsed or certified by the Federal Reserve "
              "Bank of St. Louis. By using it, you agree to the "
              "[FRED® API Terms of Use](https://fred.stlouisfed.org/docs/api/terms_of_use.html).")

    def __init__(self, db, key: Secret, series: str = "DFF, SNDR, CPIAUCSL, SP500"):
        self.setup()

    def update(self):
        if not self.key:
            raise ValueError("FRED needs a key. Add it on the Plugins page.")
        codes = [code.strip().upper() for code in self.series.split(",") if code.strip()]
        for code in codes:
            about = self._ask("", code)["seriess"][0]
            title = f"{about['title']} ({about.get('units_short', 'Index')})"
            points = self._ask("/observations", code, observation_start=f"{date.today().year - 20}-01-01")
            self.db.save_rates([(title, p["date"], float(p["value"])) for p in points["observations"]
                                if p["value"] != "."])  # "." means no value that day
        return f"Updated {len(codes)} series from FRED."

    def status(self):
        return "Working. Its series are on the Forecast page." if self.key else ""

    def _ask(self, path, code, **options):
        reply = self.get(URL + path, params=dict(series_id=code, api_key=self.key, file_type="json", **options))
        if reply.status_code == 400:
            problem = reply.json().get("error_message", "")
            raise ValueError(f"FRED didn't accept the request for {code}. {problem}")
        if not reply.ok:
            raise ValueError(f"FRED answered with error {reply.status_code}. Try later.")
        return reply.json()
