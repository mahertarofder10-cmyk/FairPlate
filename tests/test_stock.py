from datetime import date, timedelta
import pytest
import database
from app import app as flask_app


@pytest.fixture
def client(tmp_path, monkeypatch):
    test_db = str(tmp_path / "test_stock.db")
    monkeypatch.setattr(database, "DATABASE", test_db)
    database.init_db()
    flask_app.config["TESTING"] = True
    with flask_app.test_client() as test_client:
        yield test_client


def login_as_staff(client):
    with client.session_transaction() as sess:
        sess["user_id"] = 999
        sess["user_name"] = "Staff Tester"
        sess["email"] = "staff@fairplate.com"
        sess["role"] = "staff"


def test_stock_requires_login(client):
    res = client.get("/stock/")
    assert res.status_code == 302
    assert "/login" in res.headers["Location"]


def test_stock_blocks_regular_user(client):
    with client.session_transaction() as sess:
        sess["user_id"] = 998
        sess["role"] = "user"
    res = client.get("/stock/")
    assert res.status_code in (302, 403)


def test_add_food_and_clothes_with_validation(client):
    login_as_staff(client)
    future_date = (date.today() + timedelta(days=10)).strftime("%Y-%m-%d")

    # Missing expiry date for Food should show validation error
    bad_food = client.post(
        "/stock/add",
        data={"name": "Apples", "category": "Food", "quantity": "5", "expiry_date": ""},
    )
    assert b"Food items must have an expiry date" in bad_food.data

    # Valid Food item
    res_food = client.post(
        "/stock/add",
        data={"name": "Apples", "category": "Food", "quantity": "6", "expiry_date": future_date},
        follow_redirects=True,
    )
    assert b"Apples" in res_food.data

    # Valid Clothes item
    res_clothes = client.post(
        "/stock/add",
        data={"name": "Winter Coat", "category": "Clothes", "quantity": "3", "size": "Large"},
        follow_redirects=True,
    )
    assert b"Winter Coat" in res_clothes.data


def test_low_stock_threshold_under_five(client):
    login_as_staff(client)
    future_date = (date.today() + timedelta(days=10)).strftime("%Y-%m-%d")

    client.post(
        "/stock/add",
        data={"name": "Rice Bag", "category": "Food", "quantity": "4", "expiry_date": future_date},
    )
    res = client.get("/stock/")
    assert b"Low Stock" in res.data


def test_search_and_category_filter(client):
    login_as_staff(client)
    future_date = (date.today() + timedelta(days=10)).strftime("%Y-%m-%d")

    client.post("/stock/add", data={"name": "Tomatoes", "category": "Food", "quantity": "8", "expiry_date": future_date})
    client.post("/stock/add", data={"name": "Scarf", "category": "Clothes", "quantity": "7", "size": "Medium"})

    res_search = client.get("/stock/?q=Tomato")
    assert b"Tomatoes" in res_search.data
    assert b"Scarf" not in res_search.data

    res_cat = client.get("/stock/?category=Clothes")
    assert b"Scarf" in res_cat.data
    assert b"Tomatoes" not in res_cat.data


def test_quick_adjust_and_history_log(client):
    login_as_staff(client)
    future_date = (date.today() + timedelta(days=10)).strftime("%Y-%m-%d")

    client.post("/stock/add", data={"name": "Pasta", "category": "Food", "quantity": "5", "expiry_date": future_date})

    # Adjust quantity by -1 (5 -> 4, triggering Low Stock)
    client.post("/stock/adjust/1", data={"change": "-1"})
    res_list = client.get("/stock/")
    assert b"Low Stock" in res_list.data

    # Check Activity History page logs both Added and Adjusted actions
    res_history = client.get("/stock/history")
    assert res_history.status_code == 200
    assert b"Pasta" in res_history.data
    assert b"Adjusted" in res_history.data


def test_edit_and_delete_stock(client):
    login_as_staff(client)
    client.post("/stock/add", data={"name": "Gloves", "category": "Clothes", "quantity": "2", "size": "Small"})

    client.post(
        "/stock/edit/1",
        data={"name": "Wool Gloves", "category": "Clothes", "quantity": "9", "size": "Medium"},
        follow_redirects=True,
    )
    res_edit = client.get("/stock/")
    assert b"Wool Gloves" in res_edit.data

    client.post("/stock/delete/1", follow_redirects=True)
    res_del = client.get("/stock/")
    assert b"Wool Gloves" not in res_del.data


def test_export_stock_csv(client):
    login_as_staff(client)
    client.post("/stock/add", data={"name": "Bread", "category": "Food", "quantity": "2", "expiry_date": "2026-12-25"})

    res = client.get("/stock/export")
    assert res.status_code == 200
    assert res.headers["Content-Type"].startswith("text/csv")
    assert b"Bread" in res.data
    assert b"Low Stock (<5)" in res.data