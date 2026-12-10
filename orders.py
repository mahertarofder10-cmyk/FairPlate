# orders.py - browse items, place orders, order status, and locker collection
import random
from datetime import date, datetime, timedelta
from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from auth import role_required
from database import get_db

orders_bp = Blueprint("orders", __name__, url_prefix="/orders")

# The order moves through these stages, one after another
STATUSES = ["Ordered", "Packed", "Ready", "Collected"]


def is_expired(item):
    # Food with an expiry date before today is expired
    return bool(item["expiry_date"]) and item["expiry_date"] < date.today().isoformat()


def _generate_pickup_code(db):
    # Create a unique 4-digit code not currently in use by another Ready order
    while True:
        code = f"{random.randint(0, 9999):04d}"
        exists = db.execute(
            "SELECT id FROM orders WHERE pickup_code = ? AND status = 'Ready'",
            (code,),
        ).fetchone()
        if exists is None:
            return code


@orders_bp.route("/")
@role_required("recipient")
def browse():
    db = get_db()
    items = db.execute("SELECT * FROM items WHERE quantity > 0 ORDER BY category, name").fetchall()
    # Do not show expired food to recipients
    items = [item for item in items if not is_expired(item)]
    return render_template("orders/browse.html", items=items)


@orders_bp.route("/place", methods=["POST"])
@role_required("recipient")
def place_order():
    db = get_db()
    user_id = session["user_id"]

    # Rule 1: only 1 order per person every 7 days (fair for everyone)
    week_ago = (datetime.now() - timedelta(days=7)).isoformat(timespec="seconds")
    recent = db.execute(
        "SELECT id FROM orders WHERE user_id = ? AND created_at >= ?", (user_id, week_ago)
    ).fetchone()
    if recent:
        flash("You can only place 1 order per week.", "error")
        return redirect(url_for("orders.browse"))

    # Read the quantities from the form (boxes are named qty_<item id>)
    chosen = []
    for field, value in request.form.items():
        if field.startswith("qty_") and value.strip():
            if not value.strip().isdigit():
                flash("Quantities must be whole numbers.", "error")
                return redirect(url_for("orders.browse"))
            quantity = int(value)
            if quantity > 0:
                chosen.append((int(field[4:]), quantity))

    if not chosen:
        flash("Please choose at least one item.", "error")
        return redirect(url_for("orders.browse"))

    # Rule 2 and 3: item must exist, not be expired, and have enough stock
    for item_id, quantity in chosen:
        item = db.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
        if item is None:
            flash("Item not found.", "error")
            return redirect(url_for("orders.browse"))
        if is_expired(item):
            flash(f"{item['name']} has expired and cannot be ordered.", "error")
            return redirect(url_for("orders.browse"))
        if quantity > item["quantity"]:
            flash(f"Not enough {item['name']} in stock (only {item['quantity']} left).", "error")
            return redirect(url_for("orders.browse"))

    # All checks passed: save the order and reduce the stock
    now = datetime.now().isoformat(timespec="seconds")
    cursor = db.execute(
        "INSERT INTO orders (user_id, status, created_at) VALUES (?, ?, ?)", (user_id, "Ordered", now)
    )
    order_id = cursor.lastrowid
    for item_id, quantity in chosen:
        db.execute(
            "INSERT INTO order_items (order_id, item_id, quantity) VALUES (?, ?, ?)",
            (order_id, item_id, quantity),
        )
        db.execute("UPDATE items SET quantity = quantity - ? WHERE id = ?", (quantity, item_id))
    db.commit()

    flash(f"Order #{order_id} placed! We will tell you when it is ready to collect.", "success")
    return redirect(url_for("orders.my_orders"))


@orders_bp.route("/mine")
@role_required("recipient")
def my_orders():
    db = get_db()
    orders = db.execute(
        """
        SELECT o.id, o.status, o.pickup_code, o.created_at,
               GROUP_CONCAT(i.name || ' x' || oi.quantity, ', ') AS item_list
        FROM orders o
        JOIN order_items oi ON oi.order_id = o.id
        JOIN items i ON i.id = oi.item_id
        WHERE o.user_id = ?
        GROUP BY o.id
        ORDER BY o.created_at DESC
        """,
        (session["user_id"],),
    ).fetchall()
    return render_template("orders/my_orders.html", orders=orders)


@orders_bp.route("/manage")
@role_required("staff", "admin")
def manage():
    db = get_db()
    # Staff only see the order number and items - not the person's name (privacy)
    orders = db.execute(
        """
        SELECT o.id, o.status, o.created_at,
               GROUP_CONCAT(i.name || ' x' || oi.quantity, ', ') AS item_list
        FROM orders o
        JOIN order_items oi ON oi.order_id = o.id
        JOIN items i ON i.id = oi.item_id
        GROUP BY o.id
        ORDER BY o.created_at DESC
        """
    ).fetchall()
    return render_template("orders/manage.html", orders=orders, statuses=STATUSES)


@orders_bp.route("/<int:order_id>/next", methods=["POST"])
@role_required("staff", "admin")
def next_status(order_id):
    db = get_db()
    order = db.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()

    if order is None:
        flash("Order not found.", "error")
    elif order["status"] in ("Ready", "Collected"):
        # Ready orders are collected by the recipient at the locker, not by staff
        flash(f"Order #{order_id} is already {order['status']}.", "error")
    else:
        new_status = STATUSES[STATUSES.index(order["status"]) + 1]
        if new_status == "Ready":
            pickup_code = _generate_pickup_code(db)
            db.execute(
                "UPDATE orders SET status = ?, pickup_code = ? WHERE id = ?",
                (new_status, pickup_code, order_id),
            )
        else:
            db.execute("UPDATE orders SET status = ? WHERE id = ?", (new_status, order_id))
        db.commit()
        flash(f"Order #{order_id} is now {new_status}.", "success")

    return redirect(url_for("orders.manage"))


@orders_bp.route("/locker", methods=["GET", "POST"])
def locker():
    if request.method == "POST":
        code = request.form.get("code", "").strip()
        if len(code) != 4 or not code.isdigit():
            flash("Invalid code", "error")
            return render_template("orders/locker.html")

        db = get_db()
        order = db.execute(
            "SELECT * FROM orders WHERE pickup_code = ? AND status = 'Ready'",
            (code,),
        ).fetchone()

        if order is None:
            flash("Invalid code", "error")
            return render_template("orders/locker.html")

        db.execute("UPDATE orders SET status = 'Collected' WHERE id = ?", (order["id"],))
        db.commit()
        flash(f"Locker unlocked! Order #{order['id']} is now Collected.", "success")
        return redirect(url_for("orders.locker"))

    return render_template("orders/locker.html")