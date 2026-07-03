"""
Demo database layer.

In production, replace `get_connection()` with a connection to your real
read-only reporting database (Postgres/MySQL/SQL Server/etc). Everything
downstream (reports.py, main.py) only relies on `get_connection()` and
standard DB-API cursor semantics, so swapping the backend is a one-file change.
"""
import sqlite3
import random
from datetime import datetime, timedelta
from pathlib import Path

DB_PATH = Path(__file__).parent / "demo.db"

REGIONS = ["Lahore", "Karachi", "Islamabad", "Peshawar", "Multan"]
CHANNELS = ["Mobile Banking", "ATM", "Internet Banking", "Branch", "POS"]
STATUSES = ["Completed", "Failed", "Pending"]
COMPLAINT_STATUSES = ["Open", "In Progress", "Resolved", "Closed"]
PRODUCTS = ["Savings Account", "Current Account", "Credit Card", "Auto Loan", "Personal Loan", "Fixed Deposit"]


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def build_demo_database(seed: int = 42, days_back: int = 120):
    """Create and seed the demo database. Idempotent - drops and recreates tables."""
    random.seed(seed)
    conn = get_connection()
    cur = conn.cursor()

    cur.executescript(
        """
        DROP TABLE IF EXISTS transactions;
        DROP TABLE IF EXISTS complaints;
        DROP TABLE IF EXISTS sales;

        CREATE TABLE transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            txn_date TEXT NOT NULL,
            channel TEXT NOT NULL,
            region TEXT NOT NULL,
            branch TEXT NOT NULL,
            amount REAL NOT NULL,
            status TEXT NOT NULL
        );

        CREATE TABLE complaints (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            opened_date TEXT NOT NULL,
            resolved_date TEXT,
            region TEXT NOT NULL,
            branch TEXT NOT NULL,
            status TEXT NOT NULL,
            category TEXT NOT NULL
        );

        CREATE TABLE sales (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sale_date TEXT NOT NULL,
            region TEXT NOT NULL,
            branch TEXT NOT NULL,
            product TEXT NOT NULL,
            revenue REAL NOT NULL,
            units INTEGER NOT NULL
        );
        """
    )

    today = datetime.now().date()
    start = today - timedelta(days=days_back)

    # --- transactions ---
    txns = []
    d = start
    while d <= today:
        n_txns = random.randint(80, 200)
        for _ in range(n_txns):
            region = random.choice(REGIONS)
            channel = random.choices(CHANNELS, weights=[35, 20, 20, 15, 10])[0]
            status = random.choices(STATUSES, weights=[88, 7, 5])[0]
            amount = round(random.uniform(500, 250000), 2)
            branch = f"{region} Branch {random.randint(1, 3)}"
            txns.append((d.isoformat(), channel, region, branch, amount, status))
        d += timedelta(days=1)
    cur.executemany(
        "INSERT INTO transactions (txn_date, channel, region, branch, amount, status) VALUES (?,?,?,?,?,?)",
        txns,
    )

    # --- complaints ---
    complaints = []
    d = start
    while d <= today:
        n = random.randint(2, 12)
        for _ in range(n):
            region = random.choice(REGIONS)
            branch = f"{region} Branch {random.randint(1, 3)}"
            status = random.choices(COMPLAINT_STATUSES, weights=[20, 15, 35, 30])[0]
            resolved = None
            if status in ("Resolved", "Closed"):
                resolved = (d + timedelta(days=random.randint(1, 10))).isoformat()
            category = random.choice(["Card Issue", "Transaction Dispute", "Service Delay", "App Issue", "Fraud Alert"])
            complaints.append((d.isoformat(), resolved, region, branch, status, category))
        d += timedelta(days=1)
    cur.executemany(
        "INSERT INTO complaints (opened_date, resolved_date, region, branch, status, category) VALUES (?,?,?,?,?,?)",
        complaints,
    )

    # --- sales ---
    sales = []
    d = start
    while d <= today:
        n = random.randint(10, 40)
        for _ in range(n):
            region = random.choice(REGIONS)
            branch = f"{region} Branch {random.randint(1, 3)}"
            product = random.choice(PRODUCTS)
            units = random.randint(1, 15)
            revenue = round(units * random.uniform(2000, 60000), 2)
            sales.append((d.isoformat(), region, branch, product, revenue, units))
        d += timedelta(days=1)
    cur.executemany(
        "INSERT INTO sales (sale_date, region, branch, product, revenue, units) VALUES (?,?,?,?,?,?)",
        sales,
    )

    conn.commit()
    conn.close()


if __name__ == "__main__":
    build_demo_database()
    print(f"Demo database built at {DB_PATH}")
