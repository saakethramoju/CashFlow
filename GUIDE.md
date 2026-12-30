# CashFlow guide

This guide is also in the app, on the **Guide** page. The people and amounts in it are made up.

## Start here

CashFlow answers one question: **what should I do with my money today?** You tell it what you have, earn, spend, and owe. It works out the best use of every dollar and gives you a short list, such as "Pay car loan $800" or "Move $1,000 into savings".

**It never moves money.** It is a calculator, not a bank. You make each payment yourself on your bank's website or app.

### The first time (about 20 minutes)

1. On **My money**, add one item for each account, paycheck, bill, card, and loan.
2. Set a **minimum** for each account. This is the amount you never want to go below, and it's your main safety net. Everything above it can be put to use.
3. Fix anything marked **Needs info**. Those items are left out until you do.

### Each time after that (about 5 minutes)

1. Open **Plan** and correct any balance that is different from your bank.
2. Press **Make my plan**.
3. Do the steps under **Do this today** at your bank.
4. Enter what you did, and press **Save these balances**.

### When to do it

Any day works. The most useful times are payday, a few days before a big bill, and whenever something changes, such as a raise, a new loan, or a surprise cost. After each plan, **What's coming next** suggests when to come back. If you skip a month, nothing breaks. Correct your balances and carry on.

## How it decides

### The order it follows

1. **Pay what's due today.**
2. **Keep enough for bills coming soon.** This is the next 14 days, and you can change it. It doesn't count on paychecks that haven't arrived.
3. **Fill your minimums** if an account is below its own.
4. **Put everything left where it helps most.** Paying off a 24% card saves more than a savings account at 4% earns, so the card comes first. If your savings earn more than a loan costs, the savings come first.

It checks every date in your plan together, so it won't spend money today that you need for a bill later in the plan.

### An example

Sam has $5,000 in checking and gets paid $2,000 in 10 days.

| What Sam entered | Details |
|---|---|
| Checking (main account) | $5,000, minimum $500 |
| Savings | $1,000, earns 4%, minimum $2,000 |
| Rent | $1,200, due in 3 days |
| Groceries | $100 a week, next in 4 days |
| Visa | $400, paid in full, due in 9 days |
| Store card | $900 at 24%, not paid in full |
| Car loan | $9,000 at 7%, $250 due in 16 days |

The plan says:

| Do this today | Why |
|---|---|
| Keep in Checking: $2,300 | $1,800 of bills in the next 14 days (rent, 2 weeks of groceries, and the Visa) + $500 minimum |
| Move into Savings: $1,000 | Fills its minimum |
| Pay Store card: $900 | The highest interest, at 24% |
| Pay Car loan: $800 | What is left goes to the next highest, at 7% |

That adds up to the $5,000 Sam has. The Visa waits, because paying it on its due date costs no interest.

### What each step means at your bank

| CashFlow says | What you do |
|---|---|
| **Keep in** Checking $2,300 | Nothing. This is what should be left once you finish the other steps. |
| **Pay** Car loan $800 | Make an $800 payment on the lender's website, from your main account. If it's an extra payment and the lender asks, put it toward principal. |
| **Move into** Savings $1,000 | Transfer $1,000 from your main account to that one. |
| **Take out of** Savings $500 | Transfer $500 from that account to your main account. Do this first. |
| **Receive from** something | Nothing. That money arrives by itself. |

If there is nothing to pay or move, leave your money where it is.

### What it can't know

- Anything you haven't entered. A missing bill makes a plan look better than it is.
- Surprises. That is what minimums are for.
- Whether investments will go up or down. It treats the yearly return you enter as certain, so enter a cautious one.

Extra payments on a loan are hard to get back, so check those steps twice before you make them.

## Where numbers come from

There are two separate groups of numbers. Mixing them up is the easiest way to get confused.

### 1. Your numbers. These decide your plan

Balances, pay, bills, loan rates, savings rates, and the returns you expect. **You enter these, and they stay the same until you change them.** The only exception is balances and loan details from a bank plugin, and you accept those first.

| Number | Where to get it | When to update it |
|---|---|---|
| Account balances | Your bank's website, or a bank plugin | Before each plan |
| Savings rate | Your bank's website. Look for "APY" | When your bank changes it. Check about once a month |
| What you owe on loans and cards | The lender's website, or a bank plugin | Before each plan |
| Loan and card rates | Your loan statement, or a bank connection | Rarely. Most loan rates are fixed |
| Pay, bills, and required payments | Your pay stub and bills | When they change |
| Investment and 401(k) returns | Your own guess. Nobody knows these | Rarely. Stay cautious |
| Tax tables | Built into the app | They're for 2027 |

Between updates, the app adds the interest that builds up on savings and loans, so those balances stay close.

### 2. Public numbers. These are for information

Treasury rates, stock market history, and Federal Reserve data. Plugins download them, and they update by themselves when you open the app. **They aren't your bank's rates, your investments, or your trades.** They feed the charts and predictions on Forecast.

Only one plugin lets public numbers into your plan: **Expected savings rates**. It takes the savings rate you entered and moves it up or down on later dates, the way the bond market expects. It never changes the rate you saved, and it hardly matters in a plan of 1 month.

### What each plugin changes

| Plugin | Its data comes from | Updates | What it changes in your plan |
|---|---|---|---|
| **Bank files** | Files you download from your bank | When you load a file | Balances you accept |
| **Bank connections (Plaid)** | Your banks and lenders | Once a day | Balances, rates, and payments you accept |
| **Find repeating bills and pay** | Your bank transactions | With new transactions | Nothing until you add a suggestion |
| **Estimate everyday spending** | Your bank transactions | With new transactions | Nothing until you add a suggestion |
| **Expected savings rates** | US Treasury rates | Once a day | What your savings earn on later dates |
| **Good and bad markets** | The returns you entered | With each plan | Nothing. It adds a comparison |
| **US Treasury rates** | The US Treasury | Once a day | Nothing by itself |
| **US stock market history** | A free Dartmouth College data set | Once a week | Nothing |
| **FRED economic data** | The Federal Reserve | Once a day | Nothing |
| **Predictions** | Your History, and the data above | When you press a button | Nothing |

"By itself" means when you open the app. Nothing runs while it's closed.

### How to see where a number came from

- **My money:** the small gray line under each item says where its numbers came from, and when.
- **Plan:** under your plan, **What this plan is based on** lists every number it used, with its source.
- **History:** every number you ever saved, with its source.
- **Forecast:** the line under the menu says where that data comes from.
- **Plugins:** each one says where its data comes from and what it changes.

### What to do with historical data

**Your own history** builds up by itself as you save balances. Use it to see whether your net worth is growing, to fix a wrong number, and to check whether past plans were right. The more often you update your balances, the more useful it gets.

**Market history** needs nothing from you. If you have investments, turn on **US stock market history** and **Predictions**, then press **Show my range** on Forecast. It replays real good and bad months from the past on your plan, to show how far your net worth could rise or fall. If you don't have investments, you can skip it.

The app never buys or sells anything, and it doesn't follow individual stocks.

## Every page

### Plan

**1. Check your balances.** These are the balances and rates you last saved, plus interest since then. The table says where each one came from.
- **Save my changes** saves what you typed over and uses it from now on.
- **Try these without saving** puts the new numbers in a what-if, so your saved balances stay the same.
- **Mark all as checked today** says that everything is still right.

**What has already happened today?** shows up only when something is due today. Tick what your balances already include, so it isn't counted twice.

**Make your plan.**
- **How far ahead** is usually 1 month. Choose longer if you're saving for something, because a plan can't see past its last day.
- **Main account** is where your pay arrives and your bills are paid from. It starts as the first account you added. Choose any other one.
- **Days of bills to keep in it** is how careful to be. Higher is safer. 0 turns it off.

**Do this today** is the answer. Everything below it is there to explain or check.

**After you've moved the money, update your balances** takes what you did and works out your new balances. You see them now and after before you save. If you'd rather not use it, correct your balances in step 1 next time. Both end up in the same place.

**What's coming next** lists later dates. **Scheduled** items come from the dates you entered. Items that **may change** are decided again by each new plan, so don't act on them early.

**Where this gets you** shows your net worth, debt, and interest on the last day. Net worth is everything you own minus everything you owe.

**What this plan is based on** lists every number the plan used, where it came from, and whether a plugin changed anything.

### My money

One item for each real thing in your life. Add as many of each kind as you need.

| To add | Use |
|---|---|
| Checking, savings, or cash | **Checking or savings** |
| Paycheck, freelance work, a refund, or a gift | **Income** |
| Taxes on pay, if you entered pay before tax | **Tax on pay**, one for each tax |
| Rent, insurance, subscriptions | **Bill or spending** |
| Groceries, eating out, gas, fun | **Bill or spending**, every week |
| A trip, a laptop, a down payment | **Bill or spending**, once, on the day you'll pay |
| Credit cards | **Credit card**, one for each |
| Car, student, home, or personal loans | **Loan**, one for each |
| A loan you're thinking about | **Loan**, with the date you'll borrow it under More options |
| 401(k) or 403(b) from your pay | **401(k) or workplace plan** |
| IRA, brokerage account, index funds | **Investment or IRA** |
| A house or car you want in your net worth | **Investment or IRA**, with a yearly limit of 0 so that the plan never puts money into it |

Count each cost once. If you buy groceries with a credit card, enter them as that card's new charges each month **or** as their own item, not both.

**Edit** opens an item:
- **More options** has the settings that most people can skip.
- **Make this my main account** makes your pay arrive there and your bills come out of it.
- **Close** stops using an item but keeps its history. **Delete** removes both.

**Excel file** is for many items at once. Download it, fill it in, and load it back. Items you leave out of the file stay as they are.

**Bank data** reads balances and transactions from your bank. It needs the Bank files or Bank connections plugin.
1. **Load a file** you downloaded from your bank, or connect the bank.
2. **Match** each account to one of your items, once. Press **+** if it isn't an item yet.
3. **Accept** the new numbers. Your plan uses them only after you do.

### What-ifs

My money and Plan normally show your **real plan**. A what-if is a separate copy, for questions such as "what if I buy a car?" or "what if I lose my job?".

- **New what-if** makes a copy and opens it on My money, where you change anything you like. Whatever you don't change keeps following your real numbers.
- A banner at the top shows when you're working on a what-if. **Back to my real plan** leaves it.
- **Compare** puts your plans side by side: net worth, debt, interest, lowest cash, and where the money goes.
- **Use it for real** puts its changes in your real plan. **Delete** drops it.

### Forecast

Appears when the Predictions plugin is on. It never changes your plan.
- **My net worth** plays out your plan 2,000 times with different luck, and shows a bad, middle, and good result.
- **Rates and markets** predicts one number, such as an interest rate. Several methods compete on the past, and the best one is used only if it beats assuming nothing changes.
- **Were past plans right?** puts what old plans expected next to what happened.

### History

A record of your real plan.
- **Over time** charts your net worth, or any one item.
- **Every saved number** lists each number, when you saved it, and on which page. Fix or delete any wrong one.
- **Past plans** shows what each plan said and what you did.

### Plugins

Optional extras that you switch on or off. The app works without any of them. Each one says whether it uses the internet and whether it can change your plan.

| Plugin | Turn it on if |
|---|---|
| **Bank files** | You'd rather load a file from your bank than type balances |
| **Bank connections (Plaid)** | You want to connect your bank directly, with your own Plaid account |
| **Find repeating bills and pay** | You have bank transactions loaded and want it to spot items you forgot |
| **Estimate everyday spending** | You have bank transactions loaded and don't know what you spend on groceries and similar |
| **Good and bad markets** | You have investments and want to know if today's steps depend on the market |
| **Expected savings rates** | Your plans are longer than a few months. It is the only one that changes your plan by itself |
| **Predictions** | You want the Forecast page |
| **US Treasury rates** | You want rates to chart and predict, or you use Expected savings rates |
| **US stock market history** | You have investments and use the Forecast page |
| **FRED economic data** | You want to follow other economic numbers. Most people can skip it |

### My data

- **What's saved** lists everything in your file, and when each thing gets saved.
- **Go back to this copy** returns to an earlier day. A copy is made the first time you open the app each day, and the last 30 are kept.
- **Download a copy of my data now** gives you a backup to keep somewhere safe.
- **Use a different folder** moves your data, or opens another person's.

### Settings

Switch between dark and light mode, and choose the accent color: one from the list, or any color you like. Your choice is saved.

## Examples

What different people enter, and what to expect.

### Paying off credit cards

**Enter:** each card with its rate and minimum payment, and untick "I pay it in full every month".

**Expect:** minimums on every card, and everything extra on the one with the highest rate. When it's gone, the money moves to the next one.

### Student loans and a first job

**Enter:** each loan on its own, because their rates differ. Set a minimum in savings for emergencies.

**Expect:** savings filled to their minimum first. Then extra money goes to the highest rate loan, unless your savings earn more than that loan costs.

### Paycheck to paycheck

**Enter:** every bill with its real due date, and each payday.

**Expect:** a red **Not enough money** message if a bill comes before the money does, with the date and the amount. You see it early enough to move a due date or cut something. In a what-if, change the bill's date to see if that fixes it.

### Freelance or uneven income

**Enter:** each payment you're sure of as its own income, once, on the day you expect it. Leave out the ones you aren't sure of.

**Expect:** a careful plan. Raise the days of bills to keep to 30 or more, and plan again when money arrives.

### Saving for something

**Enter:** the trip, car, or down payment as a one-time spending item on its date.

**Expect:** money held back for it instead of going to debt. Plan at least through that date. The plan warns you if it ends too soon.

### Workplace retirement plan with a match

**Enter:** pay before tax, a tax item for each tax, and the 401(k) with its match.

**Expect:** it compares each dollar of your pay in the 401(k) with paying debt or saving. A match often wins, up to its limit. The answer depends on the yearly return and future tax rate you enter, which are guesses.

### No debt

**Enter:** your accounts and investments with cautious yearly returns.

**Expect:** minimums first, then whatever you gave the highest return. Investments can lose money, so keep what you'll need soon in an account minimum.

### Couples and families

**Enter:** both incomes and all shared bills, with one main account they go through.

**Expect:** one plan for the household. If you keep money separate, each person can use their own data folder.

## Questions

**Where do my balances come from?**
From you. They are the last numbers you saved, plus interest since then. If you use a bank plugin, new ones wait on My money, under Bank data, until you accept them.

**Do balances and rates update by themselves?**
No, not the ones your plan uses. **Bank files** and **Bank connections (Plaid)** can bring in new ones, and you accept them first. Your savings rate always comes from you. Treasury and other market rates do update by themselves, but they're separate.

**How do I know my saved numbers are right?**
Compare step 1 on Plan with your bank's website. Your bank is always right. If they differ, type the bank's number over the old one and save. Do this before each plan.

**What if I save something wrong?**
Press **Undo** on the message that appears. Later, fix it on History, or go back to an earlier day on My data.

**What if I moved a different amount than it said?**
Enter the amount you really moved. If you skipped a step, enter 0.

**Is it tied to one bank or account?**
No. The main account can be any checking or savings account you add. Change it on Plan, or with Edit on My money.

**Can I ignore a step?**
Yes. The next plan starts from your real balances, whatever you did.

**Why does it tell me to keep so much in checking?**
The reason is under the amount: bills due soon, plus your minimum. Lower either one if you want less there.

**Why does the plan change each time?**
Your balances, dates, and rates change, so the best use of your money does too. Only today's steps are meant to be followed.

**Is this financial advice?**
No. It does the math on the numbers you enter. You decide what to do.
