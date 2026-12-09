from flask import Flask, render_template
from database import init_db, close_db
from auth import auth_bp
from stock import stock_bp
from orders import orders_bp

app = Flask(__name__)
app.secret_key = "change-this-later"  # needed for login sessions

# Connect each team member's part of the app
app.register_blueprint(auth_bp)    # Person 1
app.register_blueprint(stock_bp)   # Person 2
app.register_blueprint(orders_bp)  # Person 3

app.teardown_appcontext(close_db)


@app.route("/")
def home():
	return render_template("home.html")


if __name__ == "__main__":
	init_db()
	app.run(debug=True)
