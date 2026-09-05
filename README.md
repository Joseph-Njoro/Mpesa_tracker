# M-Pesa Tracker

## About

I built this because no existing tool solved my problem honestly. My FOSS SMS
messenger could not load my full M-Pesa history. I did not trust a Play Store
app with my transaction history, and I run a heavily customized Android setup
with microG instead of Google Play services, so most of those apps do not
even install. The Safaricom web portal
breaks once the transaction count grows past a small threshold. So I built my
own pipeline, entirely on my Android phone, using Termux.

This project reads my M-Pesa SMS messages directly from my phone, parses them
into a structured ledger, and turns a year of scattered text messages into a
real financial picture. I use it to see exactly where my money goes, Fuliza dependency, spending rate over time, which payments are fixed and which are discretionary, and
how close I am to my savings goal.

## Owner

Built and maintained by Joseph Njoroge.

GitHub, Jos3ph-Njoro
Portfolio, joseph-njoroge.vercel.app

This is a personal project. The design decisions, the parsing rules, and the
priorities behind what got built first are mine.

## What it does

I extract M-Pesa messages using Termux:API, parse every message type I have
personally encountered (sent money, received money, paybill, till, Fuliza,
M-Shwari, Lock Savings, airtime, agent withdrawals, failed transactions, and
more) into a SQLite database, then generate two views of that data. A static
HTML dashboard with charts and a searchable table, and a formatted Excel
workbook for anyone who prefers a spreadsheet.

The dashboard shows my total income and spend, my savings rate by month, how
often I have needed Fuliza and what it has cost me in fees, which payments
are recurring versus one off, my progress toward my savings goal, and my
balance trend over time.

Everything runs automatically every fifteen minutes through Android's own job
scheduler, with the code pushed to a private repository and the actual
financial data backed up separately, encrypted, because those two things
should never be treated the same way.

## Why this design

I do not trust any single message format to hold forever. Safaricom's
wording drifts, and new transaction types show up that I have never seen
before. So every message that does not match a known pattern lands in a
separate table instead of being dropped or guessed at. I review that table,
send myself the real wording, and add a precise pattern. Nothing gets
invented.

I do not trust a spreadsheet app to stay fast once the data grows. A workbook
with thousands of rows and embedded charts is heavy by nature, so the
dashboard is a plain HTML file with inline SVG charts and no external
dependency. It opens instantly regardless of how much history it holds.

I do not put financial data in git history in the clear. Code and data are
two separate concerns here. The code auto pushes on every run. The database
only leaves my phone encrypted, and only when I choose to back it up.

## Setup

```
pkg install termux-api python gnupg
pip install openpyxl
```

I installed Termux:API from F-Droid, opened it once, and granted SMS
permission when Android asked. No Shizuku, no root, none of that is needed
for reading my own messages.

## First run

```
python3 fetch_and_parse.py --limit 0
python3 reparse_unparsed.py
python3 export_ledger.py
python3 generate_dashboard.py
```

Or simply `./Help_menu.sh` and choose option one, which does all of it.

## Daily use

I run `./Help_menu.sh` when I want to do something by hand. It gives me a
menu to run everything, open the dashboard or the spreadsheet directly,
see a quick summary in the terminal, set or check my savings goal, review
anything unparsed, take an encrypted backup, or check whether the automated
job is still registered.

The automated job itself runs every fifteen minutes without me touching
anything.

```
termux-job-scheduler --script $(pwd)/run_all.sh --period-ms 900000 --persisted true
```

## Structure

`patterns.py` holds every message format I have taught the system to recognize.
`db.py` defines the SQLite schema.
`fetch_and_parse.py` pulls new messages and classifies them.
`reparse_unparsed.py` retries anything that failed to match after I update the patterns.
`aggregates.py` computes every derived number, totals, monthly and weekly trends, recurring payments, Fuliza dependency, in one place, so the spreadsheet and the dashboard can never quietly disagree with each other.
`export_ledger.py` and `generate_dashboard.py` build the two output views from those same numbers.
`goals.py` and `set_goal.py` handle my savings goal.
`backup.sh` encrypts the database for safekeeping. 
`run_all.sh` ties the automated cycle together.

## A living project

This started as a way to answer one question, where did last week's money
go / nlipeleka wapi pesa ... 
It has grown into a full personal finance system built entirely from a phone, with no server, no third party app, and no data leaving my control unless I encrypt it myself first. 
I intend to keep extending it as my own financial habits change.
