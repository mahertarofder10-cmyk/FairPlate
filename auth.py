# auth.py - register, login, roles and locker (Person 1)
from functools import wraps
from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
from database import get_db

auth_bp = Blueprint("auth", __name__)

ROLES = ("recipient", "staff", "admin")


def login_required(view):
    # Use @login_required above a page that needs the user to be logged in
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please log in first.", "error")
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)
    return wrapped


def role_required(*roles):
    # Use @role_required("staff", "admin") above a page only those roles can open
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if not session.get("user_id"):
                flash("Please log in first.", "error")
                return redirect(url_for("auth.login"))
            if session.get("role") not in roles:
                flash("You do not have permission to open that page.", "error")
                return redirect(url_for("home"))
            return view(*args, **kwargs)
        return wrapped
    return decorator


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        # Check the form is filled in correctly
        if not name or not email or not password:
            flash("Please fill in all fields.", "error")
        elif len(password) < 6:
            flash("Password must be at least 6 characters.", "error")
        else:
            db = get_db()
            existing = db.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
            if existing:
                flash("An account with this email already exists.", "error")
            else:
                # Save the user with a hashed (scrambled) password - never plain text
                db.execute(
                    "INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, ?)",
                    (name, email, generate_password_hash(password), "recipient"),
                )
                db.commit()
                flash("Account created. Please log in.", "success")
                return redirect(url_for("auth.login"))

    return render_template("auth/register.html")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        db = get_db()
        user = db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()

        # Same message for wrong email OR wrong password (safer)
        if user is None or not check_password_hash(user["password_hash"], password):
            flash("Wrong email or password.", "error")
        else:
            # Remember who is logged in
            session.clear()
            session["user_id"] = user["id"]
            session["name"] = user["name"]
            session["role"] = user["role"]
            flash(f"Welcome, {user['name']}!", "success")
            return redirect(url_for("home"))

    return render_template("auth/login.html")


@auth_bp.route("/logout")
def logout():
    session.clear()
    flash("You have logged out.", "success")
    return redirect(url_for("home"))


@auth_bp.route("/admin/users", methods=["GET", "POST"])
@role_required("admin")
def manage_users():
    db = get_db()

    if request.method == "POST":
        user_id = int(request.form.get("user_id", 0))
        new_role = request.form.get("role", "")

        if new_role not in ROLES:
            flash("Invalid role.", "error")
        elif user_id == session.get("user_id"):
            flash("You cannot change your own role.", "error")
        else:
            db.execute("UPDATE users SET role = ? WHERE id = ?", (new_role, user_id))
            db.commit()
            flash("Role updated.", "success")

    users = db.execute("SELECT id, name, email, role FROM users ORDER BY name").fetchall()
    return render_template("auth/users.html", users=users, roles=ROLES)