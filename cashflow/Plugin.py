"""A Plugin adds something optional to the app. Nothing in it runs until you turn it on."""
import inspect
import sys

import keyring
import requests

from .Item import arguments, Secret


class Plugin:
    """Define any of these, and the app shows or uses it wherever it fits:

    update()        get the latest data. Returns a sentence saying what came in
    read(...)       understand a file you load (see BankFiles)
    connect(...)    link an outside account (see Plaid)
    suggest()       items to add or change: [dict(name, type, settings, why)]
    adjust(items)   change the items just before a plan is worked out
    cases(plan)     {description: function(items)} to work out next to each plan
    status()        a sentence for the Plugins page
    """
    label, group = None, "Other"
    effect = "Information only"  # or "Asks you first", or "Changes your plan"
    data_from = None  # where its data comes from
    affects = "Nothing."  # which numbers in your plan it can change
    updates = None  # when its data changes, if it has no refresh
    where = None  # where its results show up: (page, part of that page, words for the button)
    needs = None  # another plugin it can't work without
    refresh = None  # run update() by itself every this many days
    online = None  # who it contacts, for anything that uses the internet
    notice = None  # text its provider requires

    def setup(self):
        """Store the constructor's arguments on self."""
        vars(self).update(arguments(sys._getframe(1)))

    def get(self, url, **options):
        """Whatever a web address returns. Raises ValueError with a readable problem."""
        try:
            reply = requests.request(options.pop("method", "GET"), url, timeout=30, **options)
        except requests.RequestException as problem:
            raise ValueError(f"Couldn't reach {self.online or url.split('/')[2]} "
                             f"({type(problem).__name__}). Check your internet connection.") from None
        return reply


def available():
    """Every plugin, including ones you add to Plugins/."""
    return {cls.__name__: cls for cls in Plugin.__subclasses__()}


def state(db, name):
    return {"on": False, "settings": {}} | db.setting(f"plugin:{name}", {})


def save_state(db, name, **changes):
    db.save_setting(f"plugin:{name}", state(db, name) | changes)


def start(db, name):
    """The plugin, with your settings and keys."""
    from .Planner import fields
    cls, saved = available()[name], state(db, name)["settings"]
    values = {}
    for field, (kind, default) in fields(cls).items():
        value = secret(f"{name}:{field}") if kind is Secret else saved.get(field)
        values[field] = value if value is not None or default is inspect._empty else default
    return cls(db, **values)


def active(db, ability):
    """The plugins that are on and define this method."""
    return [start(db, name) for name, cls in available().items()
            if hasattr(cls, ability) and state(db, name)["on"]]


# ---- Keys live in this computer's password store, never in your data file ----

def secret(name):
    try:
        return keyring.get_password("CashFlow", name)
    except keyring.errors.KeyringError:
        return None


def save_secret(name, value):
    try:
        if value:
            keyring.set_password("CashFlow", name, value)
        elif secret(name):
            keyring.delete_password("CashFlow", name)
    except keyring.errors.KeyringError as problem:
        raise ValueError("This computer has no password store that CashFlow can use, so the key "
                         f"wasn't saved. {problem}") from None
