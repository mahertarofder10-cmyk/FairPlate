import sqlite3

import pytest

import database
from app import app as flask_app


# ---------- Setup: every test gets a fresh, empty test database ----------

@pytest.fixture
def client(tmp_path, monkeypatch):
	test_db = str(tmp_path / "test.db")
	monkeypatch.setattr(database, "DATABASE", test_db)  # never touch the real fairplate.db
	database.init_db()                                   # tables + demo users + demo items
	flask_app.config["TESTING"] = True
	with flask_app.test_client() as test_client:
		test_client.db_path = test_db
		yield test_client


def register(client, name="Test User", email="test@test.com", password="secret123"):
	return client.post("/register", data={"name": name, "email": email, "password": password},
					   follow_redirects=True)


def login(client, email="test@test.com", password="secret123"):
	return client.post("/login", data={"email": email, "password": password}, follow_redirects=True)


def login_recipient(client):
	register(client)
	return login(client)


def login_staff(client):
	return login(client, "staff@fairplate.com", "staff123")


def item_id(client, name):
	con = sqlite3.connect(client.db_path)
	row = con.execute("SELECT id FROM items WHERE name = ?", (name,)).fetchone()
	con.close()
	return row[0]


def stock_of(client, name):
	con = sqlite3.connect(client.db_path)
	row = con.execute("SELECT quantity FROM items WHERE name = ?", (name,)).fetchone()
	con.close()
	return row[0]


# ---------- Login and register (Issue #2) ----------

def test_T01_home_page_loads(client):
	response = client.get("/")
	assert response.status_code == 200
	assert b"Welcome to FairPlate" in response.data


def test_T02_register_new_account(client):
	response = register(client)
	assert b"Account created" in response.data


def test_T03_register_rejects_short_password(client):
	response = register(client, password="123")
	assert b"at least 6 characters" in response.data


def test_T04_register_rejects_duplicate_email(client):
	register(client)
	response = register(client)
	assert b"already exists" in response.data


def test_T05_login_rejects_wrong_password(client):
	register(client)
	response = login(client, password="wrongpass")
	assert b"Wrong email or password" in response.data


def test_T06_password_is_stored_hashed(client):
	register(client)
	con = sqlite3.connect(client.db_path)
	stored = con.execute("SELECT password_hash FROM users WHERE email = 'test@test.com'").fetchone()[0]
	con.close()
	assert stored != "secret123"  # never plain text (NFR1)


def test_T07_login_success(client):
	response = login_recipient(client)
	assert b"Welcome, Test User" in response.data


def test_T08_logout(client):
	login_recipient(client)
	response = client.get("/logout", follow_redirects=True)
	assert b"You have logged out" in response.data


# ---------- Roles and security (Issue #3) ----------

def test_T09_logged_out_user_sent_to_login(client):
	response = client.get("/stock/", follow_redirects=True)
	assert b"Please log in first" in response.data


def test_T10_recipient_cannot_open_stock(client):
	login_recipient(client)
	response = client.get("/stock/", follow_redirects=True)
	assert b"do not have permission" in response.data


def test_T11_recipient_cannot_open_admin_users(client):
	login_recipient(client)
	response = client.get("/admin/users", follow_redirects=True)
	assert b"do not have permission" in response.data


def test_T12_staff_can_open_stock(client):
	login_staff(client)
	response = client.get("/stock/")
	assert response.status_code == 200


def test_T13_admin_can_change_a_role(client):
	register(client)
	login(client, "admin@fairplate.com", "admin123")
	con = sqlite3.connect(client.db_path)
	user_id = con.execute("SELECT id FROM users WHERE email = 'test@test.com'").fetchone()[0]
	con.close()
	response = client.post("/admin/users", data={"user_id": user_id, "role": "staff"},
						   follow_redirects=True)
	assert b"Role updated" in response.data


# ---------- Stock (Issues #4, #5, #6) ----------

def test_T14_staff_can_add_food(client):
	login_staff(client)
	client.post("/stock/add", data={"name": "Beans", "category": "Food", "quantity": "10",
									"expiry_date": "2030-01-01"})
	assert stock_of(client, "Beans") == 10


def test_T15_add_stock_rejects_empty_name(client):
	login_staff(client)
	response = client.post("/stock/add", data={"name": "", "category": "Food", "quantity": "5",
											   "expiry_date": "2030-01-01"})
	assert b"Item name is required" in response.data


def test_T16_food_needs_expiry_date(client):
	login_staff(client)
	response = client.post("/stock/add", data={"name": "Soup", "category": "Food", "quantity": "5",
											   "expiry_date": ""})
	assert b"must have an expiry date" in response.data


def test_T17_low_stock_label_shown(client):
	login_staff(client)
	response = client.get("/stock/")  # demo item Milk has 4 left (fewer than 5)
	assert b"Low Stock" in response.data


def test_T18_expiring_soon_label_shown(client):
	login_staff(client)
	response = client.get("/stock/")  # demo item Milk expires in 2 days
	assert b"Expiring Soon" in response.data


# ---------- Orders (Issues #7, #8, #9) ----------

def test_T19_recipient_does_not_see_expired_food(client):
	login_recipient(client)
	response = client.get("/orders/")
	assert b"Rice 1kg" in response.data
	assert b"Bread" not in response.data  # demo Bread expired yesterday


def test_T20_place_order_reduces_stock(client):
	login_recipient(client)
	before = stock_of(client, "Rice 1kg")
	response = client.post("/orders/place", data={f"qty_{item_id(client, 'Rice 1kg')}": "2"},
						   follow_redirects=True)
	assert b"placed" in response.data
	assert stock_of(client, "Rice 1kg") == before - 2


def test_T21_empty_order_rejected(client):
	login_recipient(client)
	response = client.post("/orders/place", data={}, follow_redirects=True)
	assert b"choose at least one item" in response.data


def test_T22_order_more_than_stock_rejected(client):
	login_recipient(client)
	response = client.post("/orders/place", data={f"qty_{item_id(client, 'Milk 1L')}": "99"},
						   follow_redirects=True)
	assert b"Not enough Milk 1L" in response.data


def test_T23_expired_food_cannot_be_ordered(client):
	login_recipient(client)
	response = client.post("/orders/place", data={f"qty_{item_id(client, 'Bread')}": "1"},
						   follow_redirects=True)
	assert b"has expired" in response.data


def test_T24_only_one_order_per_week(client):
	login_recipient(client)
	rice = f"qty_{item_id(client, 'Rice 1kg')}"
	client.post("/orders/place", data={rice: "1"})
	response = client.post("/orders/place", data={rice: "1"}, follow_redirects=True)
	assert b"1 order per week" in response.data


def test_T25_staff_see_order_without_customer_name(client):
	login_recipient(client)
	client.post("/orders/place", data={f"qty_{item_id(client, 'Rice 1kg')}": "1"})
	client.get("/logout")
	login_staff(client)
	response = client.get("/orders/manage")
	assert b"#1" in response.data
	assert b"Test User" not in response.data  # privacy (NFR3)


def test_T26_staff_move_order_to_ready(client):
	login_recipient(client)
	client.post("/orders/place", data={f"qty_{item_id(client, 'Rice 1kg')}": "1"})
	client.get("/logout")
	login_staff(client)
	client.post("/orders/1/next")                                   # Ordered -> Packed
	response = client.post("/orders/1/next", follow_redirects=True)  # Packed -> Ready
	assert b"Waiting for collection" in response.data
