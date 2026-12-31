"""Your items as an Excel file: one sheet per kind of item, one row per item."""
import inspect
import io
from datetime import date, datetime

from openpyxl import Workbook, load_workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

from .Item import Every, Money, Rate
from .Planner import REPEATS, about, fields, is_item, kinds, label, required, to_text, words
from .TaxTables import TAX_TABLES, read_brackets
from .Item import Brackets


OLD_NAMES = {"Loan": "Loan or card balance", "Expense": "Bill or purchase", "Tax": "Tax on pay"}  # so files from earlier versions still load


def _sheet_name(kind):
    return "".join(c for c in label(kind) if c not in r"[]:*?/\\")[:31]


def write(items):
    """items: rows from Database.items(). Returns the file as bytes."""
    book, names = Workbook(), {i["id"]: i["name"] for i in items}
    book.remove(book.active)
    for kind, cls in kinds().items():
        sheet, notes = book.create_sheet(_sheet_name(kind)), about(cls)[1]
        sheet.append(["Name *"] + [words(f, cls) + (" *" if required(f, d) else "")
                                   for f, (_, d) in fields(cls).items()])
        for column, (field, (type_, _)) in enumerate(fields(cls).items(), start=2):
            letter = sheet.cell(1, column).column_letter
            if field in notes:
                sheet.cell(1, column).comment = Comment(notes[field], "CashFlow", width=320, height=90)
            if type_ is Every:
                choices = DataValidation(type="list", formula1=f'"{",".join(REPEATS)}"', allow_blank=True)
                sheet.add_data_validation(choices)
                choices.add(f"{letter}2:{letter}200")
            if type_ is bool:
                choices = DataValidation(type="list", formula1='"Yes,No"', allow_blank=True)
                sheet.add_data_validation(choices)
                choices.add(f"{letter}2:{letter}200")
            style = "0.00%" if type_ is Rate else "yyyy-mm-dd" if type_ is date else \
                "#,##0.00" if type_ is Money else "General"
            for row in range(2, 201):
                sheet.cell(row, column).number_format = style
        for row, item in enumerate((i for i in items if i["type"] == kind), start=2):
            sheet.cell(row, 1, item["name"])
            for column, (field, (type_, default)) in enumerate(fields(cls).items(), start=2):
                value = item["settings"].get(field, None if default is inspect._empty else to_text(default))
                if is_item(type_):
                    value = names.get(value)
                elif type_ is Every:
                    value = value or "Once"
                elif type_ is bool:
                    value = "Yes" if value else "No"
                elif type_ is date and value:
                    value = date.fromisoformat(value)
                sheet.cell(row, column, value)
        for cell in sheet[1]:
            cell.font, cell.fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="0F7B5F")
            cell.alignment = Alignment(wrap_text=True, vertical="center")
            sheet.column_dimensions[cell.column_letter].width = 34 if cell.column == 1 else 18
        sheet.freeze_panes = "B2"
    file = io.BytesIO()
    book.save(file)
    return file.getvalue()


def read(file):
    """Returns [(name, kind, settings)]. Links to other items are given by name.

    Raises ValueError naming the sheet and cell of the first problem.
    """
    try:
        book = load_workbook(file, data_only=True)
    except Exception:
        raise ValueError("That isn't an Excel file CashFlow can read.") from None
    found = []
    for kind, cls in kinds().items():
        name = next((n for n in (_sheet_name(kind), OLD_NAMES.get(kind)) if n in book.sheetnames), None)
        if name is None:
            continue
        sheet = book[name]
        heads = [str(c.value or "").rstrip(" *").strip().lower() for c in sheet[1]]
        columns = {f: heads.index(title) for f in fields(cls)
                   for title in {words(f, cls).lower(), words(f).lower()} if title in heads}
        for row in sheet.iter_rows(min_row=2):
            name = str(row[0].value or "").strip()
            if not name:
                if any(c.value is not None for c in row):
                    raise ValueError(f"{sheet.title}, row {row[0].row}: the name is missing.")
                continue
            settings = {}
            for field, column in columns.items():
                cell, (type_, _) = row[column], fields(cls)[field]
                try:
                    settings[field] = _value(type_, cell.value)
                except (ValueError, TypeError):
                    raise ValueError(f"{sheet.title}, cell {cell.coordinate}: I can't use "
                                     f"\"{cell.value}\" as {words(field, cls).lower()}.") from None
            found.append((name, kind, settings))
    if not found:
        raise ValueError("I didn't find any items in that file. Start from the file CashFlow makes.")
    names = [name.lower() for name, _, _ in found]
    if twice := next((n for n in names if names.count(n) > 1), None):
        raise ValueError(f"More than one item is named \"{twice}\". Give each one its own name.")
    return found


def _value(type_, value):
    if value is None or value == "":
        return None
    if type_ is Every:
        name = str(value).strip().capitalize()
        if name not in REPEATS:
            raise ValueError
        return name
    if type_ is date:
        return value.date().isoformat() if isinstance(value, datetime) else \
            date.fromisoformat(str(value).strip()[:10]).isoformat()
    if type_ is TAX_TABLES and value not in TAX_TABLES:
        raise ValueError
    if type_ is Brackets:
        read_brackets(str(value))
    if type_ is bool:
        if str(value).strip().lower() not in ("yes", "no", "true", "false", "1", "0"):
            raise ValueError
        return str(value).strip().lower() in ("yes", "true", "1")
    if type_ in (Money, Rate):
        return float(value)
    return int(value) if type_ is int else str(value).strip()


def load(db, file):
    """Add or update your real items from an Excel file. Returns how many of each."""
    found = read(file)
    ids = {i["name"].lower(): i for i in db.items(closed=True)}
    links = {name.lower() for name, _, _ in found} | set(ids)
    for name, kind, settings in found:  # check everything before saving anything
        if name.lower() in ids and ids[name.lower()]["type"] != kind:
            raise ValueError(f"{name} is already a different kind of item.")
        for field, (type_, _) in fields(kinds()[kind]).items():
            if is_item(type_) and settings.get(field) and settings[field].lower() not in links:
                raise ValueError(f"{name}: there is no item named {settings[field]}.")
    added = 0
    for name, kind, settings in found:  # items first, then the links between them
        plain = {f: v for f, v in settings.items() if not is_item(fields(kinds()[kind])[f][0])}
        old = ids.get(name.lower())
        new_id = db.save_item(name, kind, (old["settings"] if old else {}) | plain, old and old["id"],
                              source="Excel file")
        added += old is None
        ids[name.lower()] = db.item(new_id)
    for name, kind, settings in found:
        linked = {f: ids[v.lower()]["id"] if v else None for f, v in settings.items()
                  if is_item(fields(kinds()[kind])[f][0])}
        if linked:
            item = ids[name.lower()]
            db.update({item["id"]: linked}, "Excel file") if not item["closed"] else None
    return added, len(found) - added


def write_history(history, runs, transactions=()):
    """Everything saved over time, every past plan, and every bank transaction, as bytes."""
    book = Workbook()
    for sheet, title, rows in ((book.active, "Numbers", history), (book.create_sheet(), "Past plans", runs),
                               (book.create_sheet(), "Transactions", transactions)):
        sheet.title = title
        if rows:
            columns = [c for c in rows[0] if c not in ("entry", "id", "account_id", "key", "debt")]
            sheet.append(columns)
        for row in rows:
            sheet.append([row[c] for c in columns])
            for cell in sheet[sheet.max_row]:
                if cell.data_type == "f":  # a name that starts with =
                    cell.data_type = "s"
        for cell in sheet[1]:
            cell.font = Font(bold=True)
            sheet.column_dimensions[cell.column_letter].width = 24
        sheet.freeze_panes = "A2"
    file = io.BytesIO()
    book.save(file)
    return file.getvalue()
