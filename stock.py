import csv
import io
from datetime import date, datetime
from flask import Blueprint, render_template, request, redirect, url_for, session, Response
from database import get_db
from auth import role_required

stock_bp = Blueprint("stock", __name__, url_prefix="/stock")


def log_stock_action(db, action, item_name, details):
    db.execute(
        """
        CREATE TABLE IF NOT EXISTS stock_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            action TEXT NOT NULL,
            item_name TEXT NOT NULL,
            details TEXT NOT NULL,
            performed_by TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )
    user_label = session.get("user_name") or session.get("email") or "Staff"
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    db.execute(
        "INSERT INTO stock_logs (action, item_name, details, performed_by, created_at) VALUES (?, ?, ?, ?, ?)",
        (action, item_name, details, user_label, timestamp),
    )


def enrich_item(row, today):
    item = dict(row)
    item["low_stock"] = item["quantity"] < 5
    item["expiry_status"] = None

    if item["category"] == "Food" and item["expiry_date"]:
        exp_date = datetime.strptime(item["expiry_date"], "%Y-%m-%d").date()
        days_left = (exp_date - today).days
        if days_left < 0:
            item["expiry_status"] = "Expired"
        elif days_left <= 3:
            item["expiry_status"] = "Expiring Soon"

    return item


@stock_bp.route("/")
@role_required("staff", "admin")
def stock_list():
    db = get_db()
    rows = db.execute("SELECT * FROM items ORDER BY id DESC").fetchall()

    today = date.today()
    all_items = [enrich_item(row, today) for row in rows]

    # Summary statistics across all inventory
    summary = {
        "total_items": len(all_items),
        "total_units": sum(i["quantity"] for i in all_items),
        "low_stock_count": sum(1 for i in all_items if i["low_stock"]),
        "expiring_count": sum(1 for i in all_items if i["expiry_status"] in ("Expiring Soon", "Expired")),
    }

    # Search and filter parameters
    search_query = request.args.get("q", "").strip()
    category_filter = request.args.get("category", "").strip()
    alert_filter = request.args.get("alert", "").strip()

    filtered_items = all_items
    if search_query:
        filtered_items = [i for i in filtered_items if search_query.lower() in i["name"].lower()]
    if category_filter:
        filtered_items = [i for i in filtered_items if i["category"] == category_filter]
    if alert_filter == "low_stock":
        filtered_items = [i for i in filtered_items if i["low_stock"]]
    elif alert_filter == "expiring":
        filtered_items = [i for i in filtered_items if i["expiry_status"] in ("Expiring Soon", "Expired")]

    return render_template(
        "stock/stock_list.html",
        items=filtered_items,
        summary=summary,
        search_query=search_query,
        category_filter=category_filter,
        alert_filter=alert_filter,
    )


@stock_bp.route("/add", methods=["GET", "POST"])
@role_required("staff", "admin")
def add_stock():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        category = request.form.get("category", "")
        quantity_str = request.form.get("quantity", "0")
        expiry_date = request.form.get("expiry_date", "").strip()
        size = request.form.get("size", "").strip()

        if not name:
            return render_template("stock/add_stock.html", error="Item name is required.",
                                   name=name, category=category, quantity=quantity_str,
                                   expiry_date=expiry_date, size=size)

        try:
            quantity = int(quantity_str)
        except ValueError:
            quantity = 0

        if quantity < 1:
            return render_template("stock/add_stock.html", error="Quantity must be 1 or more.",
                                   name=name, category=category, quantity=quantity_str,
                                   expiry_date=expiry_date, size=size)

        if category == "Food" and not expiry_date:
            return render_template("stock/add_stock.html", error="Food items must have an expiry date.",
                                   name=name, category=category, quantity=quantity_str,
                                   expiry_date=expiry_date, size=size)

        if category == "Clothes" and not size:
            return render_template("stock/add_stock.html", error="Clothes items must have a size.",
                                   name=name, category=category, quantity=quantity_str,
                                   expiry_date=expiry_date, size=size)

        db = get_db()
        db.execute(
            "INSERT INTO items (name, category, quantity, expiry_date, size) VALUES (?, ?, ?, ?, ?)",
            (name, category, quantity, expiry_date if category == "Food" else None, size if category == "Clothes" else None)
        )
        log_stock_action(db, "Added", name, f"Added {quantity} unit(s) under {category}")
        db.commit()
        return redirect(url_for("stock.stock_list"))

    return render_template("stock/add_stock.html")


@stock_bp.route("/edit/<int:item_id>", methods=["GET", "POST"])
@role_required("staff", "admin")
def edit_stock(item_id):
    db = get_db()
    item = db.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        category = request.form.get("category", "")
        quantity_str = request.form.get("quantity", "0")
        expiry_date = request.form.get("expiry_date", "").strip()
        size = request.form.get("size", "").strip()

        if not name:
            return render_template("stock/edit_stock.html", item=item, error="Item name is required.")

        try:
            quantity = int(quantity_str)
        except ValueError:
            quantity = 0

        if quantity < 1:
            return render_template("stock/edit_stock.html", item=item, error="Quantity must be 1 or more.")

        if category == "Food" and not expiry_date:
            return render_template("stock/edit_stock.html", item=item, error="Food items must have an expiry date.")

        if category == "Clothes" and not size:
            return render_template("stock/edit_stock.html", item=item, error="Clothes items must have a size.")

        db.execute(
            "UPDATE items SET name = ?, category = ?, quantity = ?, expiry_date = ?, size = ? WHERE id = ?",
            (name, category, quantity, expiry_date if category == "Food" else None, size if category == "Clothes" else None, item_id)
        )
        log_stock_action(db, "Edited", name, f"Updated item (Quantity: {quantity}, Category: {category})")
        db.commit()
        return redirect(url_for("stock.stock_list"))

    return render_template("stock/edit_stock.html", item=item)


@stock_bp.route("/adjust/<int:item_id>", methods=["POST"])
@role_required("staff", "admin")
def adjust_stock(item_id):
    db = get_db()
    item = db.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
    change = request.form.get("change", "0")

    if item and change in ("1", "-1"):
        delta = int(change)
        new_qty = item["quantity"] + delta
        if new_qty >= 1:
            db.execute("UPDATE items SET quantity = ? WHERE id = ?", (new_qty, item_id))
            sign = "+1" if delta == 1 else "-1"
            log_stock_action(db, "Adjusted", item["name"], f"Quick adjust ({sign}): {item['quantity']} -> {new_qty}")
            db.commit()

    return redirect(url_for("stock.stock_list"))


@stock_bp.route("/delete/<int:item_id>", methods=["POST"])
@role_required("staff", "admin")
def delete_stock(item_id):
    db = get_db()
    item = db.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
    if item:
        db.execute("DELETE FROM items WHERE id = ?", (item_id,))
        log_stock_action(db, "Deleted", item["name"], f"Removed item (had {item['quantity']} unit(s))")
        db.commit()
    return redirect(url_for("stock.stock_list"))


@stock_bp.route("/history")
@role_required("staff", "admin")
def stock_history():
    db = get_db()
    db.execute(
        """
        CREATE TABLE IF NOT EXISTS stock_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            action TEXT NOT NULL,
            item_name TEXT NOT NULL,
            details TEXT NOT NULL,
            performed_by TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )
    logs = db.execute("SELECT * FROM stock_logs ORDER BY id DESC LIMIT 50").fetchall()
    return render_template("stock/stock_history.html", logs=logs)


@stock_bp.route("/export")
@role_required("staff", "admin")
def export_stock_csv():
    db = get_db()
    rows = db.execute("SELECT * FROM items ORDER BY id DESC").fetchall()
    today = date.today()
    items = [enrich_item(row, today) for row in rows]

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["ID", "Name", "Category", "Quantity", "Expiry Date", "Size", "Low Stock (<5)", "Expiry Status"])

    for item in items:
        writer.writerow([
            item["id"],
            item["name"],
            item["category"],
            item["quantity"],
            item["expiry_date"] or "-",
            item["size"] or "-",
            "Yes" if item["low_stock"] else "No",
            item["expiry_status"] or "OK",
        ])

    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=fairplate_stock_report.csv"},
    )