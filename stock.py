from datetime import date, datetime
from flask import Blueprint, render_template, request, redirect, url_for
from database import get_db
from auth import role_required

stock_bp = Blueprint("stock", __name__, url_prefix="/stock")


@stock_bp.route("/")
@role_required("staff", "admin")
def stock_list():
    db = get_db()
    rows = db.execute("SELECT * FROM items ORDER BY id DESC").fetchall()

    today = date.today()
    items = []
    for row in rows:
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

        items.append(item)

    return render_template("stock/stock_list.html", items=items)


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
        db.commit()
        return redirect(url_for("stock.stock_list"))

    return render_template("stock/edit_stock.html", item=item)


@stock_bp.route("/delete/<int:item_id>", methods=["POST"])
@role_required("staff", "admin")
def delete_stock(item_id):
    db = get_db()
    db.execute("DELETE FROM items WHERE id = ?", (item_id,))
    db.commit()
    return redirect(url_for("stock.stock_list"))