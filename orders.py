# orders.py - browse items, place orders, order status (Person 3)
from flask import Blueprint, render_template

orders_bp = Blueprint("orders", __name__, url_prefix="/orders")


@orders_bp.route("/")
def browse():
    return render_template("orders/browse.html")
