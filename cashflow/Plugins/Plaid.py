import uuid

from cashflow.Item import Secret
from cashflow.Plugin import Plugin, save_secret, secret

KINDS = {"Bank or card": "transactions", "Loans": "liabilities", "Investments": "investments"}


class Plaid(Plugin):
    """Connects your bank, card, loan, and investment accounts, so you don't have to type balances or
    download files. It can only read. It never asks for permission to move money.

    You need your own Plaid account. Its free Trial covers 10 connections in the US and Canada, and
    removing one doesn't give it back, so try the practice banks first.

    client_id: from dashboard.plaid.com, under Developers and then Keys
    key: the secret on the same page. Practice banks have their own (Sandbox)
    practice: use Plaid's made-up banks. Sign in to them with user_good and pass_good
    country: US or CA
    """
    label, group = "Bank connections (Plaid)", "Bring in your bank data"
    effect, where = "Asks you first", ("money", "Bank data", "Open Bank data")
    data_from = "Your own banks and lenders, through Plaid."
    affects = "Balances, and the rates and payments of cards and loans, but only the ones you accept on Bank data."
    refresh = 1
    online = "Plaid, which passes along your bank data"
    kinds = KINDS

    def __init__(self, db, client_id: Secret, key: Secret, practice: bool = True, country: str = "US"):
        self.setup()

    def _ask(self, path, **body):
        if not (self.client_id and self.key):
            raise ValueError("Plaid needs your client ID and key. Add them on the Plugins page.")
        host = "sandbox" if self.practice else "production"
        reply = self.get(f"https://{host}.plaid.com{path}", method="POST",
                         json=dict(client_id=self.client_id, secret=self.key, **body))
        try:
            answer = reply.json()
        except ValueError:
            raise ValueError(f"Plaid answered with error {reply.status_code}. Try later.") from None
        if not reply.ok:
            raise PlaidProblem(answer)
        return answer

    def status(self):
        n = len(self.connections())
        return f"{n} connected" + (" (practice banks)." if self.practice else ".") if self.key else ""

    # ---- Connections ----

    def connections(self):
        """The ones made with practice banks and with real banks are kept apart."""
        return [c for c in self.db.setting("plaid", []) if c["practice"] == self.practice]

    def _save(self, connection=None, remove=None):
        rows = [c for c in self.db.setting("plaid", []) if c["id"] not in (remove, (connection or {}).get("id"))]
        self.db.save_setting("plaid", rows + ([connection] if connection else []))

    def connect(self, kind=None, connection=None):
        """The address of Plaid's sign-in page. connection: sign in to an old one again."""
        user = self.db.setting("plaid:user") or str(uuid.uuid4())
        self.db.save_setting("plaid:user", user)
        body = dict(client_name="CashFlow", language="en", country_codes=[self.country.strip().upper()],
                    user={"client_user_id": user}, hosted_link={})
        if connection:
            body["access_token"] = secret(f"Plaid:{connection['id']}")
        else:
            main = KINDS[kind]
            body |= dict(products=[main], required_if_supported_products=[p for p in KINDS.values() if p != main],
                         transactions={"days_requested": 730})
        answer = self._ask("/link/token/create", **body)
        self.db.save_setting("plaid:link", {"token": answer["link_token"], "again": connection and connection["id"]})
        return answer["hosted_link_url"]

    def finish(self):
        """Collect what you connected on the sign-in page."""
        link = self.db.setting("plaid:link")
        if not link:
            raise ValueError("Start a connection first.")
        sessions = self._ask("/link/token/get", link_token=link["token"]).get("link_sessions") or []
        if link["again"]:
            for c in self.connections():
                if c["id"] == link["again"]:
                    self._save(c | {"problem": None})
        else:
            added = [a for s in sessions for a in (s.get("results") or {}).get("item_add_results") or []]
            if not added:
                raise ValueError("Plaid hasn't finished yet. Complete the sign-in in the other tab, then try again.")
            for new in added:
                got = self._ask("/item/public_token/exchange", public_token=new["public_token"])
                save_secret(f"Plaid:{got['item_id']}", got["access_token"])
                self._save(dict(id=got["item_id"], name=(new.get("institution") or {}).get("name") or "Bank",
                                practice=self.practice, cursor=None, problem=None))
        self.db.save_setting("plaid:link", None)
        return self.update()

    def disconnect(self, connection):
        """Stop sharing. What was already brought in stays, unless it came from a practice bank."""
        if token := secret(f"Plaid:{connection['id']}"):
            try:
                self._ask("/item/remove", access_token=token)
            except PlaidProblem as problem:
                if problem.code not in ("ITEM_NOT_FOUND", "INVALID_ACCESS_TOKEN"):
                    raise
            save_secret(f"Plaid:{connection['id']}", None)
        for account in connection.get("accounts", []) if self.practice else []:
            self.db.delete_account(account)
        self._save(remove=connection["id"])

    # ---- Data ----

    def update(self):
        new, problems = 0, []
        for connection in self.connections():
            try:
                new += self._update(connection)
            except PlaidProblem as problem:
                if problem.code == "ITEM_LOGIN_REQUIRED":
                    self._save(connection | {"problem": "Sign in again"})
                problems.append(f"{connection['name']}: {problem}")
        count = len(self.connections())
        text = f"{new} new transaction{'s' * (new != 1)} from {count} connection{'s' * (count != 1)}."
        if problems:
            raise ValueError(" ".join([text, *problems]))
        return text

    def _update(self, connection):
        token = secret(f"Plaid:{connection['id']}")
        if not token:
            raise PlaidProblem({"error_message": "its key isn't on this computer. Disconnect it and connect again."})
        answer = self._ask("/accounts/get", access_token=token)
        products = {*(answer["item"].get("products") or []), *(answer["item"].get("billed_products") or [])}
        facts = {a["account_id"]: self._facts(a) for a in answer["accounts"]}
        if "liabilities" in products:
            for account, more in self._debts(token).items():
                facts.get(account, {}).update(more)
        ids = {}
        for a in answer["accounts"]:
            name = f"{connection['name']} {a['name']}" + (f" {a['mask']}" if a.get("mask") else "")
            ids[a["account_id"]] = self.db.save_account("Plaid", a["account_id"], name, facts[a["account_id"]])
        connection = connection | {"accounts": list(ids.values()), "problem": None}
        self._save(connection)
        return self._transactions(connection, token, ids) if "transactions" in products else 0

    def _facts(self, account):
        facts = {"debt": account["type"] in ("credit", "loan")}
        facts["kind"] = {"credit": "CreditCard", "loan": "Loan", "investment": "Investment",
                         "brokerage": "Investment"}.get(account["type"])
        if (balance := account["balances"].get("current")) is not None:
            facts["balance"] = balance
        return facts

    def _debts(self, token):
        """{account: {rate, payment, first}}, leaving out whatever the lender doesn't share."""
        found = {}
        owed = self._ask("/liabilities/get", access_token=token)["liabilities"]
        for debt in owed.get("credit") or []:
            rate = next((a["apr_percentage"] for a in debt.get("aprs") or [] if a["apr_type"] == "purchase_apr"), None)
            found[debt["account_id"]] = (rate, debt.get("minimum_payment_amount"), debt)
        for debt in owed.get("student") or []:
            found[debt["account_id"]] = (debt.get("interest_rate_percentage"), debt.get("minimum_payment_amount"), debt)
        for debt in owed.get("mortgage") or []:
            found[debt["account_id"]] = ((debt.get("interest_rate") or {}).get("percentage"),
                                         debt.get("next_monthly_payment"), debt)
        return {account: {k: v for k, v in dict(
            rate=None if rate is None else round(rate / 100, 6), payment=payment,
            first=debt.get("next_payment_due_date")).items() if v is not None}
            for account, (rate, payment, debt) in found.items()}

    def _transactions(self, connection, token, ids):
        for attempt in range(3):  # Plaid asks to start over if data changes partway through
            cursor, changed, removed = connection["cursor"], [], []
            try:
                while True:
                    page = self._ask("/transactions/sync", access_token=token, count=500,
                                     **({"cursor": cursor} if cursor else {}))
                    changed += page["added"] + page["modified"]
                    removed += page["removed"]
                    cursor = page["next_cursor"]
                    if not page["has_more"]:
                        break
                break
            except PlaidProblem as problem:
                if problem.code != "TRANSACTIONS_SYNC_MUTATION_DURING_PAGINATION" or attempt == 2:
                    raise
        new = 0
        for account, row_id in ids.items():
            new += self.db.save_transactions(row_id, [
                (t["transaction_id"], t["date"], -t["amount"], t.get("merchant_name") or t["name"],
                 ((t.get("personal_finance_category") or {}).get("primary") or "").replace("_", " ").capitalize() or None)
                for t in changed if t["account_id"] == account and not t["pending"]])
        self.db.write(*[("DELETE FROM transactions WHERE key = ?", t["transaction_id"]) for t in removed])
        self._save(connection | {"cursor": cursor or None})
        return new


class PlaidProblem(ValueError):
    def __init__(self, answer):
        self.code = answer.get("error_code")
        super().__init__(answer.get("display_message") or answer.get("error_message") or "Something went wrong.")
