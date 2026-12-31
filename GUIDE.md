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

### Next best step

This is the normal way to plan. It works down a list, and extra money goes to the first step that isn't finished:

1. **Bills and regular payments.**
2. **Cash cushion.** Cash to always keep, across all your accounts. It starts as a month of bills plus your account minimums, and you choose exactly what counts.
3. **Employer match.** If your workplace plan has one, this comes next because it's extra pay.
4. **Loans at or above your rate.** The highest rate goes first. You choose the rate, and 6% is a common rule of thumb.
5. **Retirement savings,** up to the yearly limit.
6. **Loans below that rate.**

You don't need a savings target or an end date. Make a plan each payday, and it picks up from wherever you are. The list under **Do this today** shows which step you're on.

**The two numbers you choose:**
- **Cash cushion, in months of bills.** One month is a start. Three to six months is a common goal once high-rate debt is gone. Open **What's in your cushion** to tick what counts or add an extra amount.
- **Pay extra on loans at this rate or more.** Lower it to be debt-free sooner. Raise it to start saving sooner. To see how much it matters, make a what-if with a different rate, then press **Compare**.

An IRA or investment counts as retirement savings when it has a **yearly limit**. If it has none, it gets money only after every step is done, or to reach its **Build it up to at least** amount, which comes right after the cushion.

### Highest net worth by a date

The other way to plan. It ignores the list and finds the moves that leave you with the most on one date. $1 of debt paid counts the same as $1 saved, so the highest rate always wins, and a short plan will rarely suggest an IRA. It's useful for testing a purchase or a deadline.

### In both

- **Money for bills due soon stays put.** This is the next 14 days, and you can change it. It doesn't count on paychecks that haven't arrived.
- **Each account's minimum** is kept.
- It checks every date in your plan together, so it won't spend money today that you need for a bill later in the plan.

### An example

Sam has $8,000 in checking and gets paid $2,000 in 10 days. Sam keeps one month of bills plus the account minimums as a cushion, and uses 6%.

| What Sam entered | Details |
|---|---|
| Checking (main account) | $8,000, minimum $500 |
| Savings | $1,000, earns 4%, minimum $0 |
| Rent | $1,200, due in 3 days |
| Visa | $400, paid in full, due in 9 days |
| Store card | $900 at 24%, not paid in full, $35 due in 20 days |
| Car loan | $9,000 at 7%, $250 due in 16 days |
| Student loan | $5,000 at 4%, $60 due in 16 days |
| IRA | $1,000, yearly limit $7,500 |

The plan says:

| Do this today | Why |
|---|---|
| Keep in Checking: $2,100 | $1,600 of bills in the next 14 days (rent and the Visa) + $500 minimum |
| Move into Savings: $943 | The rest of Sam's cash, where it earns 4% |
| Pay Store card: $900 | 24% is the highest rate |
| Pay Car loan: $4,057 | 7% is also at or above 6% |

That adds up to the $8,000 Sam has. After rent and the Visa, Sam still has a full month of bills plus the $500 minimum in cash. The student loan gets only its regular $60, because 4% is below 6%. Once the car loan is gone, extra money goes to the IRA.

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

## Data sources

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

What each plugin does is under **Plugins** in this guide.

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

## Plugins

A plugin is an extra feature that you switch on or off. **You don't need any of them.** The plan works from the numbers you enter.

They come in three kinds:
- **Bring in your bank data,** so you type less.
- **Follow rates and markets,** which only collects public numbers for charts and predictions.
- **Get more from your plan,** which uses those numbers and yours.

### All of them at a glance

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

### Bank files

**What it does:** adds a place on My money, under Bank data, to load a file you downloaded from your bank. It reads the balance and the list of transactions.

**Example:** you download last month's activity from your checking account and load it. CashFlow says the balance is now $2,410 and asks if you want to use it. You press yes, and your plan uses $2,410.

**What the transactions are for:** the plan never uses them directly. They help the two plugins that suggest bills and spending, and they show **where your money goes** each month. For that, choose a CSV file, because it's the only kind that can hold categories.

### Bank connections (Plaid)

**What it does:** the same as Bank files, without the downloading. Plaid is a company that links apps to banks. You sign in to your bank on Plaid's page, and CashFlow gets balances, transactions, and card and loan details.

**What it needs:** your own Plaid account and its keys. Setting that up takes the most work of any plugin here. It can read your accounts but can't move money.

### Find repeating bills and pay

**What it does:** looks through your transactions for payments to the same name, of about the same size, at a steady pace. It suggests adding any that your items don't cover yet.

**Example:** it sees $15.99 to the same streaming service around the 4th of each month, and suggests a monthly bill of $15.99. Press **Add** to use it or **Ignore** to hide it.

**What it needs:** transactions from one of the bank plugins. A monthly bill has to show up at least 3 times.

### Estimate everyday spending

**What it does:** adds up everything in your transactions that isn't a regular bill, such as groceries, gas, and eating out. It takes the middle one of your last 6 months and suggests setting that much aside each week.

**Example:** your months came to $640, $700, $720, $690, $1,300, and $710. It suggests about $163 a week, or $705 a month. The $1,300 month doesn't throw it off.

**What it needs:** at least 2 full months of transactions.

### Expected savings rates

**What it does:** the plan normally assumes your savings rate never changes. This lets it drift up or down on later dates, the way bond prices suggest rates will move.

**Example:** your savings earn 4%, and the bond market expects short rates to fall by half a point over a year. A 1-year plan would then use about 3.5% by the end, which makes paying off a loan look a little better.

**Good to know:** this is the only plugin that changes your plan by itself. In a plan of 1 month it makes almost no difference. It needs US Treasury rates to be on.

### Good and bad markets

**What it does:** each time you make a plan, it makes two more: one where your investments return 10 points a year less than you expect, and one where they return 5 points more. A small table under your plan shows how each one ends.

**How to use it:** look at the **Today's steps** column. "The same" means that today's advice doesn't depend on your guess about the market. "Different" means it does, so be careful with that step.

**What it needs:** at least one investment. Without one, it shows nothing.

### US Treasury rates

**What it does:** saves the interest rates the US government pays, every business day. Savings accounts and money market funds tend to follow the shortest of these, so they hint at where your own savings rate may go.

**On its own:** just a chart on Forecast. Expected savings rates and Predictions use it.

### US stock market history

**What it does:** saves how much the whole US stock market rose or fell in each month since 1926.

**What it's for:** when Forecast shows how far your net worth could rise or fall, it borrows real good and bad stretches from this history. It isn't about any stock or fund you own.

### FRED economic data

**What it does:** saves other public numbers that you choose, such as inflation or the average savings rate in the country. They can be charted and predicted on Forecast. It needs a free key. Most people can skip it.

### Predictions

**What it does:** adds the Forecast page. It never changes your plan. The page has three parts.

**1. My net worth.** Your plan shows one future, where everything goes as expected. This plays out 2,000 futures with different luck in the market and in your spending. "If things go badly" means that 1 in 10 of them ended lower than that.

**2. Rates and markets.** Pick one number, such as the 3-month Treasury rate, and it guesses the next months. Several methods compete:

| Method | How it guesses |
|---|---|
| No change | It stays where it is today. This is surprisingly hard to beat |
| Average change | It keeps rising or falling at its usual pace |
| Exponential smoothing, Theta, and ARIMA | Standard statistics that follow recent trends and seasons |
| Neural network | It learns patterns from the past by itself. See below |
| Chronos-3 (off unless you turn it on) | A large AI model, already trained on many kinds of data |

Each method has to predict parts of the past it hasn't seen. The winner is used only if it beats "No change". If none does, the page says so and predicts no change.

**3. Were past plans right?** Compares the net worth that old plans expected with what really happened.

### What the neural network does

It is one of the methods above, and nothing more. It takes one list of monthly numbers, such as 10 years of a Treasury rate. For each point in the past, it looks at the 12 months of changes before it and what came next. From many of these examples, it learns which patterns tend to lead to a rise or a fall. Then it looks at the latest 12 months and makes its guess.

- **It is small:** 16 "neurons", where well-known AI models have billions of connections. It runs on your computer in seconds and sends nothing anywhere.
- **It doesn't know about you.** It sees only the one list of numbers you picked. It doesn't give advice, choose your payments, or change your plan.
- **It often loses.** With this little data, simple methods are usually as good or better. When it loses, it isn't used. You can see its score under **How each method did**.
- **You can turn it off** under Predictions, in Settings. Nothing in your plan changes if you do.

Your payments are worked out by a different part of the app, called an optimizer. It isn't AI. It does exact math on your numbers to find the best result, so the same numbers always give the same plan.

### Which ones to turn on

| If you want | Turn on |
|---|---|
| Only today's plan | None |
| To find bills you forgot | Bank files, Find repeating bills and pay, Estimate everyday spending |
| To know if your investments make today's steps risky | Good and bad markets |
| To see a range for your future net worth | Predictions, and US stock market history if you have investments |
| To make long plans, of a year or more | US Treasury rates, Expected savings rates |

## Every page

**Calculator**, at the bottom of the menu, opens a small window that stays with you on every page. While it is open, click any number on the page to add it to your math, or drag over several in a table. A table only reads the rows you can see. You can also type, and **Loan** works out a monthly payment. It never changes your plan.

### Plan

**1. Check your balances.** These are the balances and rates you last saved, plus interest since then. The table says where each one came from.
- **Save my changes** saves what you typed over and uses it from now on.
- **Try these without saving** puts the new numbers in a what-if, so your saved balances stay the same.
- **Mark all as checked today** says that everything is still right.

**Record a transfer** is the easy way to say that money went from one item to another: a paycheck that arrived, a bill you paid, an extra loan payment, or a move between accounts. It's here and on My money.
- **Now, or it already happened** updates both balances. If it was a planned paycheck, bill, or loan payment, keep the box ticked so it isn't counted again.
- **Later** makes your plan set the money aside and move it on that date. When the day comes, press **It happened** to update your balances. For a bill or income in the future, use its own item instead.

**What has already happened today?** shows up only when something is due today. Tick what your balances already include, so it isn't counted twice.

**Make your plan.**
- **How should it decide?** is explained under **How it decides** in this guide.
- **Cash cushion** and **Pay extra on loans at this rate or more** are the two choices for Next best step.
- **What's in your cushion** lists each bill due in that time and each account's minimum. The cushion is the total of everything ticked, plus **Extra to keep**. Unticking something only makes the cushion smaller. Bills still get paid, and minimums are still kept.
- **How far ahead** appears for Highest net worth by a date. It is usually 1 month. Choose longer if you're saving for something, because a plan can't see past its last day.
- **More options** holds the next two in Next best step. Most people set them once.
- **Main account** is where your pay arrives and your bills are paid from. It starts as the first account you added. Choose any other one.
- **Days of bills to keep in it** is how much of your cash must be in that account today, ready for bills. It counts toward your cushion, not on top of it. With little or no cushion, it also keeps bill money from going to loans.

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
| Something you sell, or a retirement withdrawal | **Income**. Choose what it comes out of under More options |
| Tax on any income you entered before tax | A percentage on the income, or **Tax** items. See Taxes below |
| Property tax, or a tax bill in April | **Bill or spending**, on its due date |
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
- **Close it** if you don't have it anymore. The plan stops using it, and its history stays.
- **Delete it** only if you added it by mistake. That erases its history too.

**Main account** is a menu under Accounts. Pick the account your pay goes into and your bills come out of.

**Credit cards** have two amounts. **You owe now** is everything on the card today. **Statement balance** is the part due on the next due date. Paying the statement balance on time avoids interest. The minimum payment only avoids a late fee, and interest is charged on the rest.

#### Taxes

Every income can be entered in one of three ways. The line under it on My money says which one it uses, and about how much arrives.

| Way | What you enter | Good for |
|---|---|---|
| **After tax** | The amount that reaches your bank | A steady paycheck. It's the simplest and most accurate |
| **Your own percentage** | The amount before tax, and **Taken out for tax**, such as 25% | Freelance work, or a quick estimate |
| **Tax tables** | The amount before tax, plus a **Tax** item for each tax | What-ifs, a 401(k), or a big one-time sale |

Use only one way for each income, or the tax is counted twice.

**Selling an investment.** Add an Income for the full sale. Under More options, choose the investment it **comes out of**, and set **Part that is taxed** to your profit's share. If you sell for $10,000 what you bought for $6,000, that is 40%. For the tax, enter your own percentage or add a Tax item with a long-term gains table. Those are for things you owned more than a year. For anything held less, use the regular federal table.

**Taking money out of a 401(k) or IRA.** Add an Income for the full withdrawal, and choose the account it comes out of. A traditional withdrawal is usually taxed like pay. Before age 59½, there is usually an extra 10%, which is one of the built-in tables.

**Your other income this year.** Tax rates rise with income. For a one-time sale or withdrawal, enter your yearly pay here on each Tax item, so the extra money is taxed at the right rate.

The built-in tables come from the IRS, Social Security, and California for 2027. They don't update by themselves. For any other tax, type its rates, such as `0: 5%` for a flat one. These are estimates, not your tax return. The plan sets the tax aside on the day the money arrives, even if you pay it later. It doesn't estimate tax on interest, dividends, or growth.

**Excel file** is for many items at once. Download it, fill it in, and load it back. Items you leave out of the file stay as they are.

**Bank data** reads balances and transactions from your bank. It needs the Bank files or Bank connections plugin.
1. **Load a file** you downloaded from your bank, or connect the bank.
2. **Match** each account to one of your items, once. Press **+** if it isn't an item yet.
3. **Accept** the new numbers. Your plan uses them only after you do.

**Where your money goes** shows up there once transactions are loaded. It lists your spending by category for up to 6 months, using the categories your bank gives. To plan for it, enter the total on your card as **New charges each month**, or add an item under Bills and spending. Don't do both.

### What-ifs

My money and Plan normally show your **real plan**. A what-if is a separate copy, for questions such as "what if I buy a car?" or "what if I lose my job?".

- **New what-if** makes a copy and opens it on My money, where you change anything you like. Whatever you don't change keeps following your real numbers.
- A banner at the top shows when you're working on a what-if. **Back to my real plan** leaves it.
- **Compare** puts your plans side by side: net worth, debt, interest, lowest cash, and where the money goes.
- **Use it for real** puts its changes in your real plan. **Delete** drops it.

**A car or anything else you finance:** add a **Loan** for the amount you'd borrow, and set **Date you will borrow it** under More options. Add the down payment as a one-time bill, and insurance as a monthly one. Then open **What's in your cushion** on Plan and untick the down payment, so it isn't held twice.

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
- **Transactions** lists everything from the bank files or connections you brought in. Pick an account, month, or category, or type part of a description, to see the total.

### Plugins

Optional extras that you switch on or off. The app works without any of them. Each one says where its data comes from, what it changes in your plan, and where you'll see it. **Plugins** in this guide explains them one by one.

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

**Expect:** a cash cushion first. Then extra money goes to the loans at 6% or more, highest rate first. The rest get their regular payments while you save for retirement.

### Paycheck to paycheck

**Enter:** every bill with its real due date, and each payday.

**Expect:** a red **Not enough money** message if a bill comes before the money does, with the date and the amount. You see it early enough to move a due date or cut something. In a what-if, change the bill's date to see if that fixes it.

### Freelance or uneven income

**Enter:** each payment you're sure of as its own income, once, on the day you expect it. Leave out the ones you aren't sure of.

**Expect:** a careful plan. Raise the days of bills to keep to 30 or more, and plan again when money arrives.

### Saving for something

**Enter:** the trip, car, or down payment as a one-time spending item on its date.

**Expect:** money held back for it when your pay before then won't cover it. Next best step looks up to a year ahead for these. It does the same for bills that come every 3 months, 6 months, or year.

### Workplace retirement plan with a match

**Enter:** pay before tax, a tax item for each tax, and the 401(k) with its match.

**Expect:** the match comes right after your cash cushion. Anything more you put in counts as retirement savings, so it waits for your high-rate loans.

### No debt

**Enter:** your accounts and investments with cautious yearly returns.

**Expect:** a cash cushion first, then IRAs up to their yearly limits, then whatever you gave the highest return. Investments can lose money, so keep what you'll need soon in an account minimum.

### Couples and families

**Enter:** both incomes and all shared bills, with one main account they go through.

**Expect:** one plan for the household. If you keep money separate, each person can use their own data folder.

## FAQ

**How do I keep a rainy day fund?**
If it has its own account, set that account's **minimum** to the size of the fund. If it doesn't, enter the amount as **Extra to keep** under **What's in your cushion**. Use one or the other, not both. Either way it is on top of your bills. In an emergency, add the cost as a one-time bill and make a new plan. It can use the fund, then builds it back up.

**Why does it never tell me to save?**
With **Next best step**, retirement savings come after your cushion and your high-rate loans. Look at the list under **Do this today** to see how far away that is. To save sooner, raise the rate for extra loan payments, or set **Build it up to at least** on the IRA. Also check that the IRA has a yearly limit.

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
No. The main account can be any checking or savings account you add. Change it on Plan, or under Accounts on My money.

**Can I ignore a step?**
Yes. The next plan starts from your real balances, whatever you did.

**Why does it tell me to keep so much in checking?**
The reason is under the amount: bills due soon, plus your minimum. Lower either one if you want less there.

**Why does the plan change each time?**
Your balances, dates, and rates change, so the best use of your money does too. Only today's steps are meant to be followed.

**Is this financial advice?**
No. It does the math on the numbers you enter. You decide what to do.
