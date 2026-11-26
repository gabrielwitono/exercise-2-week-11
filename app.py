"""Flask web app for browsing merged orders and the region summary."""

import hashlib
import json
import sqlite3
from contextlib import closing
from pathlib import Path

from flask import Flask, jsonify, render_template

BASE_DIR = Path(__file__).resolve().parent
DB_FILE = BASE_DIR / "merged_data.db"

app = Flask(__name__)


def data_version(orders, summary):
    payload = json.dumps({"orders": orders, "summary": summary}, sort_keys=True, default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def load_data():
    with closing(sqlite3.connect(DB_FILE)) as connection:
        connection.row_factory = sqlite3.Row
        orders = [
            dict(row)
            for row in connection.execute(
                """
                SELECT order_id, customer_id, customer_name, region,
                       amount, currency, amount_cny
                FROM merged_orders
                ORDER BY order_id
                """
            )
        ]
        summary = [
            dict(row)
            for row in connection.execute(
                """
                SELECT region, avg_amount_cny
                FROM region_summary
                ORDER BY region
                """
            )
        ]
    return orders, summary


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/data")
def api_data():
    orders, summary, error = [], [], None
    version = "unavailable"

    if not DB_FILE.exists():
        error = f"Database not found: {DB_FILE.name}. Run clean_and_merge.py first."
    else:
        try:
            orders, summary = load_data()
            version = data_version(orders, summary)
        except sqlite3.Error as exc:
            error = f"Could not read the database: {exc}"

    return jsonify(
        {
            "version": version,
            "orders": orders,
            "summary": summary,
            "error": error,
        }
    )


if __name__ == "__main__":
    app.run(debug=True, threaded=True)
