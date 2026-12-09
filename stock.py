from flask import Blueprint, render_template, request, redirect, url_for
from database import get_db

stock_bp = Blueprint("stock", __name__)


@stock_bp.route("/")
def stock_list():
    db = get_db()
    items = db.execute("SELECT * FROM items ORDER BY id DESC").fetchall()
    return render_template("stock/stock_list.html", items=items)


@stock_bp.route("/add", methods=["GET", "POST"])
def add_stock():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        category = request.form.get("category", "")
        quantity_str = request.form.get("quantity", "0")
        expiry_date = request.form.get("expiry_date", "").strip()
        size = request.form.get("size", "").strip()

        # Input checks (validation)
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

        # Save to database
        db = get_db()
        db.execute(
            "INSERT INTO items (name, category, quantity, expiry_date, size) VALUES (?, ?, ?, ?, ?)",
            (name, category, quantity, expiry_date if category == "Food" else None, size if category == "Clothes" else None)
        )
        db.commit()
        return redirect(url_for("stock.stock_list"))

    return render_template("stock/add_stock.html")