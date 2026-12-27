"""All numbers are made up. Replace them, then run:  python main.py"""
from datetime import date

from cashflow import MONTH, WEEK, Optimizer, max_savings, Expense, Loan, Salary, SavingsAccount

plan = Optimizer(name="My plan")

Pay = Salary("Pay", plan, 2300, first=date(2027, 1, 1))
Rent = Expense("Rent", plan, 1300, first=date(2027, 1, 1))
Groceries = Expense("Groceries", plan, 110, every=WEEK)
CarInsurance = Expense("Car insurance", plan, 780, every=6 * MONTH, first=date(2027, 3, 1))

StudentLoan = Loan("Student loan", plan, balance=18_000, rate=0.068, payment=208, first=date(2027, 1, 15))
CarLoan = Loan("Car loan", plan, balance=14_500, rate=0.072, payment=345, first=date(2027, 1, 10))
Savings = SavingsAccount("Savings", plan, balance=3_000, rate=0.035)

plan.solve(method=max_savings, filename="plan.xlsx", show=True)
