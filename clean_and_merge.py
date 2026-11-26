"""Clean order/customer data, merge it, and store it in an SQLite database."""

import csv
import sqlite3
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
ORDER_FILE = DATA_DIR / "order.txt"
CUSTOMER_FILE = DATA_DIR / "Costumer.txt"
DB_FILE = BASE_DIR / "merged_data.db"

EXCHANGE_RATES = {
    "USD": Decimal("6.9"),
    "EUR": Decimal("7.5"),
    "CNY": Decimal("1.0"),
    "JPY": Decimal("0.05"),
}

MERGED_COLUMNS = (
    "order_id",
    "customer_id",
    "amount",
    "currency",
    "amount_cny",
    "customer_name",
    "region",
)


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return [
            {key.strip(): (value or "").strip() for key, value in row.items() if key}
            for row in csv.DictReader(handle)
        ]


def clean_duplicates(rows, id_column):
    """Drop repeated full records and repeated primary-key rows (keep first)."""
    seen_records = set()
    seen_ids = set()
    cleaned = []
    for row in rows:
        record = tuple(sorted(row.items()))
        row_id = row.get(id_column)
        if record in seen_records or row_id in seen_ids:
            continue
        seen_records.add(record)
        seen_ids.add(row_id)
        cleaned.append(row)
    return cleaned


def to_cny(amount, currency):
    currency = currency.strip().upper()
    if currency not in EXCHANGE_RATES:
        raise ValueError(f"Unsupported currency: {currency!r}")
    value = Decimal(str(amount).strip()) * EXCHANGE_RATES[currency]
    return float(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def merge_data(orders, customers):
    customer_by_id = {customer["customer_id"]: customer for customer in customers}
    merged = []
    unmatched = 0

    for order in orders:
        customer = customer_by_id.get(order["customer_id"])
        if customer is None:
            unmatched += 1
            continue
        merged.append(
            {
                "order_id": order["order_id"],
                "customer_id": order["customer_id"],
                "amount": float(order["amount"]),
                "currency": order["currency"].strip().upper(),
                "amount_cny": to_cny(order["amount"], order["currency"]),
                "customer_name": customer["customer_name"],
                "region": customer["region"],
            }
        )

    return merged, unmatched


def write_database(merged):
    with sqlite3.connect(DB_FILE) as connection:
        cursor = connection.cursor()
        cursor.execute("DROP TABLE IF EXISTS merged_orders")
        cursor.execute(
            """
            CREATE TABLE merged_orders (
                order_id TEXT PRIMARY KEY,
                customer_id TEXT NOT NULL,
                amount REAL NOT NULL,
                currency TEXT NOT NULL,
                amount_cny REAL NOT NULL,
                customer_name TEXT,
                region TEXT
            )
            """
        )
        placeholders = ", ".join("?" for _ in MERGED_COLUMNS)
        cursor.executemany(
            f"INSERT INTO merged_orders ({', '.join(MERGED_COLUMNS)}) VALUES ({placeholders})",
            [tuple(row[column] for column in MERGED_COLUMNS) for row in merged],
        )

        cursor.execute("DROP TABLE IF EXISTS region_summary")
        cursor.execute(
            """
            CREATE TABLE region_summary (
                region TEXT PRIMARY KEY,
                avg_amount_cny REAL NOT NULL
            )
            """
        )
        cursor.execute(
            """
            INSERT INTO region_summary (region, avg_amount_cny)
            SELECT region, AVG(amount_cny)
            FROM merged_orders
            GROUP BY region
            """
        )
        connection.commit()


def main():
    orders = clean_duplicates(read_csv(ORDER_FILE), "order_id")
    customers = clean_duplicates(read_csv(CUSTOMER_FILE), "customer_id")
    merged, unmatched = merge_data(orders, customers)
    write_database(merged)

    print(f"Orders after cleaning: {len(orders)}")
    print(f"Customers after cleaning: {len(customers)}")
    print(f"Merged rows written to {DB_FILE}: {len(merged)}")
    if unmatched:
        print(f"Orders skipped (no matching customer): {unmatched}")
    print("region_summary written to database")


if __name__ == "__main__":
    main()
