import re
from io import BytesIO
from zipfile import BadZipFile, ZipFile

from cashflow.Plugin import Plugin

URL = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Research_Data_Factors_CSV.zip"
RETURNS, GROWTH = "US stock market, monthly return (%)", "US stock market, value of $1 since 1926"


class StockMarket(Plugin):
    """Saves every month of the US stock market since 1926, crashes and all. The Forecast page uses it to
    show how much your investments could realistically rise or fall. No account or key needed.
    """
    label, group = "US stock market history", "Follow rates and markets"
    where = ("forecast", "Rates and markets", "See the chart")
    data_from = ("A free data set from Dartmouth College, with the whole US stock market's return each month. It has "
                 "nothing to do with your own investments or trades.")
    affects = "Nothing. It only makes the range on Forecast more realistic."
    refresh, online = 7, "Dartmouth College"
    notice = "Source: Kenneth R. French Data Library."

    def __init__(self, db):
        self.setup()

    def update(self):
        reply = self.get(URL)
        try:
            with ZipFile(BytesIO(reply.content)) as files:
                rows = self.read_table(files.read(files.namelist()[0]).decode("latin-1"))
        except BadZipFile:
            rows = []
        if not rows:
            raise ValueError("The stock market history site sent something unexpected. Try later.")
        self.db.save_rates(rows)
        return self.status()

    def read_table(self, text):
        """Monthly rows look like: 192607, 2.89, -2.42, -2.75, 0.22 (market minus risk-free first, risk-free last)."""
        rows, worth = [], 1.0
        for line in text.splitlines():
            cells = [c.strip() for c in line.split(",")]
            if re.fullmatch(r"\d{6}", cells[0]) and len(cells) >= 5 and float(cells[1]) > -99:
                total, month = float(cells[1]) + float(cells[4]), f"{cells[0][:4]}-{cells[0][4:]}-01"
                worth *= 1 + total / 100
                rows += [(RETURNS, month, round(total, 4)), (GROWTH, month, worth)]
        return rows

    def status(self):
        row, = self.db.query("SELECT COUNT(*) AS n, MAX(date) AS last FROM rates WHERE name = ?", RETURNS)
        return f"{row['n']:,} months saved, through {row['last'][:7]}." if row["n"] else ""
