import re
import sqlite3
import pytest
import database
from app import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    test_db = str(tmp_path / "test_locker.db")
    monkeypatch.setattr(database, "DATABASE", test_db)
    database.init_db()
    app.config["TESTING"] = True
    with app.test_client() as client:
        yield client, test_db


def _register_and_login_recipient(client):
    client.post(
        "/register",
        data={
            "name": "Locker Tester",
            "email": "locker@test.com",
            "password": "password123",
        },
        follow_redirects=True,
    )
    client.post(
        "/login",
        data={"email": "locker@test.com", "password": "password123"},
        follow_redirects=True,
    )


def _login_staff(client):
    client.post(
        "/login",
        data={"email": "staff@fairplate.com", "password": "staff123"},
        follow_redirects=True,
    )


def test_pickup_code_generated_when_ready_and_visible_on_my_orders(client):
    c, db_path = client
    _register_and_login_recipient(c)

    conn = sqlite3.connect(db_path)
    item_id = conn.execute("SELECT id FROM items WHERE name = 'Rice 1kg'").fetchone()[0]
    conn.close()

    # Recipient places an order
    c.post("/orders/place", data={f"qty_{item_id}": "1"}, follow_redirects=True)

    conn = sqlite3.connect(db_path)
    order = conn.execute("SELECT id, pickup_code FROM orders").fetchone()
    conn.close()
    order_id = order[0]
    assert order[1] is None  # No code while Ordered

    # Staff moves order Ordered -> Packed -> Ready
    _login_staff(c)
    c.post(f"/orders/{order_id}/next", follow_redirects=True)
    c.post(f"/orders/{order_id}/next", follow_redirects=True)

    conn = sqlite3.connect(db_path)
    status, pickup_code = conn.execute(
        "SELECT status, pickup_code FROM orders WHERE id = ?", (order_id,)
    ).fetchone()
    conn.close()

    assert status == "Ready"
    assert pickup_code is not None
    assert re.fullmatch(r"\d{4}", pickup_code)

    # Recipient sees the 4-digit code on My orders
    _register_and_login_recipient(c)
    resp = c.get("/orders/mine")
    assert pickup_code.encode() in resp.data


def test_locker_valid_and_invalid_code_collection(client):
    c, db_path = client
    _register_and_login_recipient(c)

    conn = sqlite3.connect(db_path)
    item_id = conn.execute("SELECT id FROM items WHERE name = 'Pasta 500g'").fetchone()[0]
    conn.close()

    c.post("/orders/place", data={f"qty_{item_id}": "1"}, follow_redirects=True)

    conn = sqlite3.connect(db_path)
    order_id = conn.execute("SELECT id FROM orders").fetchone()[0]
    conn.close()

    _login_staff(c)
    c.post(f"/orders/{order_id}/next", follow_redirects=True)
    c.post(f"/orders/{order_id}/next", follow_redirects=True)

    conn = sqlite3.connect(db_path)
    pickup_code = conn.execute(
        "SELECT pickup_code FROM orders WHERE id = ?", (order_id,)
    ).fetchone()[0]
    conn.close()

    # Wrong code shows "Invalid code" and keeps status Ready
    bad_code = "0000" if pickup_code != "0000" else "9999"
    resp_bad = c.post("/orders/locker", data={"code": bad_code}, follow_redirects=True)
    assert b"Invalid code" in resp_bad.data

    conn = sqlite3.connect(db_path)
    status_after_bad = conn.execute(
        "SELECT status FROM orders WHERE id = ?", (order_id,)
    ).fetchone()[0]
    conn.close()
    assert status_after_bad == "Ready"

    # Correct code sets status to "Collected"
    resp_good = c.post("/orders/locker", data={"code": pickup_code}, follow_redirects=True)
    assert b"Collected" in resp_good.data

    conn = sqlite3.connect(db_path)
    status_after_good = conn.execute(
        "SELECT status FROM orders WHERE id = ?", (order_id,)
    ).fetchone()[0]
    conn.close()
    assert status_after_good == "Collected"

    # Reusing the same code after collection fails with "Invalid code"
    resp_reuse = c.post("/orders/locker", data={"code": pickup_code}, follow_redirects=True)
    assert b"Invalid code" in resp_reuse.data