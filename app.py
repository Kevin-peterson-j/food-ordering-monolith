from flask import Flask, render_template, request, redirect, session
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
import os

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "classroom-demo-key")

def database():
    db = sqlite3.connect("food.db")
    db.row_factory = sqlite3.Row
    return db

def init_db():
    with database() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY,
            name TEXT UNIQUE,
            password TEXT
        );

        CREATE TABLE IF NOT EXISTS restaurants(
            id INTEGER PRIMARY KEY,
            name TEXT,
            location TEXT
        );

        CREATE TABLE IF NOT EXISTS orders(
            id INTEGER PRIMARY KEY,
            customer TEXT,
            food TEXT,
            total INTEGER,
            payment TEXT,
            status TEXT
        );
        """)

        count = db.execute(
            "SELECT COUNT(*) FROM restaurants"
        ).fetchone()[0]

        if count == 0:
            db.executemany(
                "INSERT INTO restaurants(name,location) VALUES(?,?)",
                [
                    ("Campus Cafe", "Karunya Campus"),
                    ("Food Corner", "Coimbatore"),
                    ("Spicy Kitchen", "Coimbatore")
                ]
            )

menu = [
    {"name": "Biryani", "price": 150},
    {"name": "Pizza", "price": 200},
    {"name": "Burger", "price": 100},
    {"name": "Fried Rice", "price": 120},
    {"name": "Dosa", "price": 60}
]

@app.route("/")
def home():
    with database() as db:
        restaurants = db.execute(
            "SELECT * FROM restaurants"
        ).fetchall()

    return render_template("home.html", restaurants=restaurants)

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form["name"]
        password = request.form["password"]

        try:
            with database() as db:
                db.execute(
                    "INSERT INTO users(name,password) VALUES(?,?)",
                    (name, generate_password_hash(password))
                )
        except sqlite3.IntegrityError:
            return "Username already exists"

        session.clear()
        session["user"] = name
        return redirect("/")

    return render_template("register.html")

@app.route("/login", methods=["POST"])
def login():
    with database() as db:
        user = db.execute(
            "SELECT * FROM users WHERE name=?",
            (request.form["name"],)
        ).fetchone()

    if user and check_password_hash(
        user["password"], request.form["password"]
    ):
        session.clear()
        session["user"] = user["name"]
        return redirect("/")

    return "Invalid username or password", 401

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")

@app.route("/menu")
def food_menu():
    return render_template("menu.html", menu=menu)

@app.route("/add/<int:item>", methods=["POST"])
def add(item):
    if item < 0 or item >= len(menu):
        return "Invalid item", 400

    cart = session.get("cart", [])
    cart.append(menu[item])
    session["cart"] = cart
    return redirect("/cart")

@app.route("/cart")
def cart():
    items = session.get("cart", [])
    total = sum(i["price"] for i in items)

    return render_template(
        "cart.html", items=items, total=total
    )

@app.route("/remove/<int:item>", methods=["POST"])
def remove(item):
    items = session.get("cart", [])

    if 0 <= item < len(items):
        items.pop(item)

    session["cart"] = items
    return redirect("/cart")

@app.route("/order", methods=["POST"])
def order():
    if "user" not in session:
        return redirect("/register")

    items = session.get("cart", [])

    if not items:
        return redirect("/cart")

    food = ", ".join(i["name"] for i in items)
    total = sum(i["price"] for i in items)

    with database() as db:
        db.execute(
            """INSERT INTO orders
            (customer,food,total,payment,status)
            VALUES(?,?,?,?,?)""",
            (session["user"], food, total,
             "Demo Payment", "Order Received")
        )

    session["cart"] = []
    return redirect("/orders")

@app.route("/orders")
def orders():
    if "user" not in session:
        return redirect("/register")

    with database() as db:
        data = db.execute(
            "SELECT * FROM orders WHERE customer=?",
            (session["user"],)
        ).fetchall()

    return render_template("orders.html", orders=data)

@app.route("/order/<int:id>")
def order_detail(id):
    with database() as db:
        data = db.execute(
            "SELECT * FROM orders WHERE id=? AND customer=?",
            (id, session.get("user"))
        ).fetchone()

    if not data:
        return "Order not found", 404

    return render_template("order_detail.html", order=data)

@app.route("/update/<int:id>", methods=["POST"])
def update(id):
    if "user" not in session:
        return redirect("/register")

    status = request.form["status"]

    if status not in ["Preparing", "Picked Up", "Delivered"]:
        return "Invalid status", 400

    with database() as db:
        db.execute(
            "UPDATE orders SET status=? WHERE id=? AND customer=?",
            (status, id, session["user"])
        )

    return redirect("/order/" + str(id))

init_db()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", debug=False, port=port)