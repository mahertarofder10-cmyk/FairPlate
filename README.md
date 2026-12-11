# FairPlate 🍲

**A food bank web app with private online ordering and locker pickup.**

Many people feel embarrassed to ask a food bank for help in person, so they go without the food or winter clothes they need. Food banks also often track stock on paper, which causes waste when food passes its expiry date.

FairPlate lets people **order food and winter clothes privately online** and **collect them from a locker using a 4-digit code**, so no one has to ask face to face. Staff can manage stock, see expiry and low-stock warnings, and prepare orders without seeing the recipient's personal details.

> Software Engineering (CMS22202) group project – Ravensbourne University London, 2026.

---

## Main features

**Accounts and security**
- Register, log in and log out
- Passwords are stored **hashed** (never as plain text)
- Three roles: **Recipient**, **Staff** and **Admin** – each role only sees its own pages and menu
- Admin page to change a user's role

**Stock management (staff and admin)**
- Add, edit and delete food and clothing items (food needs an expiry date, clothes need a size)
- **Expiry warnings** for food expiring within 3 days, and expired food is marked
- **Low stock** alerts for items with fewer than 5 left
- Summary cards, search and filter, quick stock adjust
- Activity history log and **CSV export**

**Ordering (recipients)**
- Browse available items and place an order privately
- Order rules: enough stock, no expired food, **maximum 1 order per week**
- "My orders" page showing the order status and pickup code

**Order handling and locker pickup**
- Staff move orders through **Ordered → Packed → Ready**, and only see the order number (privacy)
- A random **4-digit pickup code** is created when an order is Ready
- The recipient enters the code on the **Locker** page to collect the order (simulated locker)

**Quality**
- **36 automated tests** with pytest
- **GitHub Actions** runs all tests automatically on every push and pull request

---

## Technologies used

| Part | Technology |
|---|---|
| Language | Python 3 |
| Web framework | Flask (with Blueprints – one file per feature area) |
| Database | SQLite |
| Pages | HTML templates (Jinja2) and CSS |
| Password hashing | Werkzeug security |
| Testing | pytest |
| Continuous integration | GitHub Actions |
| Project management | GitHub Issues, Project Board, branches and pull requests |

---

## Installation

You need **Python 3.10 or newer** and **Git** (or GitHub Desktop).

1. **Download the project**
   ```
   git clone https://github.com/mahertarofder10-cmyk/FairPlate.git
   cd FairPlate
   ```
2. **Install the packages**
   ```
   python -m pip install -r requirements.txt
   ```

---

## How to run the system

1. Start the app:
   ```
   python app.py
   ```
2. Open a browser and go to **http://127.0.0.1:5000**
3. To stop the app, press **Ctrl + C** in the terminal.

The database (`fairplate.db`) is created automatically the first time the app runs, with some **demo stock items** and **demo accounts**:

| Role | Email | Password |
|---|---|---|
| Admin | admin@fairplate.com | admin123 |
| Staff | staff@fairplate.com | staff123 |
| Recipient | Register a new account on the website | – |

**Try the full journey:** register as a recipient → order items → log in as staff → mark the order Packed, then Ready → log in as the recipient → copy the pickup code from "My orders" → enter it on the Locker page.

### Run the tests
```
python -m pytest -v
```
All 36 tests should pass.

---

## Project structure

```
FairPlate/
├── app.py                  Starts the app and connects the Blueprints
├── database.py             Creates the tables, demo accounts and demo stock
├── auth.py                 Register, login, logout, roles, admin users page
├── stock.py                Stock management, alerts, search, history, CSV export
├── orders.py               Browsing, ordering rules, order status, pickup code, locker
├── templates/              HTML pages (auth, stock, orders)
├── static/                 CSS files
├── tests/                  Automated pytest tests
└── .github/workflows/      GitHub Actions (runs the tests automatically)
```

---

## Group members

| Name | GitHub | Main work |
|---|---|---|
| Md Maher Tarafder | [mahertarofder10-cmyk](https://github.com/mahertarofder10-cmyk) | Project setup, database, login and roles, ordering system, automated tests, GitHub Actions |
| Mitika Singh Thapa | [Mitika77](https://github.com/Mitika77) | Stock management, expiry and low-stock alerts, stock enhancements, pickup code and locker |
| Miran Hossain | [miranhossain7](https://github.com/miranhossain7) | Checked and proofread the technical report |

---

## Known limitations

- **Simulated locker:** there is no real locker machine; the code is checked by the software only.
- **Locker security:** the Locker page accepts any valid code without checking which user owns the order and does not limit wrong attempts. A future version should require login, check the order belongs to the user and lock after several wrong codes.
- **Demo secrets in code:** the Flask secret key and demo account passwords are written in the code for testing. In real use they must be changed and stored in environment variables.
- **Local development server:** the app uses Flask's built-in server and SQLite, which are fine for a prototype but not for many users at once.
- **No notifications:** recipients are not emailed or texted when their order is ready – they check "My orders".
- **No home delivery, payments or mobile app** – these were out of scope.

---

## License

This project is licensed under the MIT License – see the [LICENSE](LICENSE) file.
