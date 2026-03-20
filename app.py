from flask import Flask, render_template, redirect, request, flash
import sqlite3, re
from flask import session
from datetime import datetime

app = Flask(__name__)

DB_NAME = "database.db"

app.secret_key = "secret123"  # needed for flash messages

# -------------------------
# DATABASE SETUP
# -------------------------
def get_db():
    return sqlite3.connect(DB_NAME)

def init_db():
    conn = get_db()
    cur = conn.cursor()

    # ROLE
    cur.execute("""
    CREATE TABLE IF NOT EXISTS role (
        role_id INTEGER PRIMARY KEY AUTOINCREMENT,
        role_name TEXT
    )
    """)

    # USER
    cur.execute("""
    CREATE TABLE IF NOT EXISTS user (
        user_id INTEGER PRIMARY KEY AUTOINCREMENT,
        first_name TEXT,
        last_name TEXT,
        email TEXT UNIQUE,
        password_hash TEXT,
        phone_number TEXT,
        loyalty_points INTEGER DEFAULT 0,
        role_id INTEGER,
        FOREIGN KEY (role_id) REFERENCES role(role_id)
    )
    """)

    # PRODUCER
    cur.execute("""
    CREATE TABLE IF NOT EXISTS producer (
        producer_id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        business_name TEXT,
        business_description TEXT,
        join_date TEXT,
        farm_location TEXT,
        FOREIGN KEY (user_id) REFERENCES user(user_id)
    )
    """)

    # CATEGORY
    cur.execute("""
    CREATE TABLE IF NOT EXISTS category (
        category_id INTEGER PRIMARY KEY AUTOINCREMENT,
        category_name TEXT,
        category_description TEXT
    )
    """)

    # PRODUCT
    cur.execute("""
    CREATE TABLE IF NOT EXISTS product (
        product_id INTEGER PRIMARY KEY AUTOINCREMENT,
        producer_id INTEGER,
        category_id INTEGER,
        product_name TEXT,
        description TEXT,
        price REAL,
        stock_quantity INTEGER,
        origin TEXT,
        availability_status TEXT,
        FOREIGN KEY (producer_id) REFERENCES producer(producer_id),
        FOREIGN KEY (category_id) REFERENCES category(category_id)
    )
    """)

    # BASKET
    cur.execute("""
    CREATE TABLE IF NOT EXISTS basket (
        basket_id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        FOREIGN KEY (user_id) REFERENCES user(user_id)
    )
    """)

    # BASKET ITEM
    cur.execute("""
    CREATE TABLE IF NOT EXISTS basket_item (
        basket_item_id INTEGER PRIMARY KEY AUTOINCREMENT,
        basket_id INTEGER,
        product_id INTEGER,
        quantity INTEGER,
        FOREIGN KEY (basket_id) REFERENCES basket(basket_id),
        FOREIGN KEY (product_id) REFERENCES product(product_id)
    )
    """)

    # ORDER
    cur.execute("""
    CREATE TABLE IF NOT EXISTS orders (
        order_id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        order_date TEXT,
        total_price REAL,
        delivery_method TEXT,
        delivery_address TEXT
    )
    """)

    # User Preference
    cur.execute("""
    CREATE TABLE IF NOT EXISTS orders (
        order_id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        order_date TEXT,
        total_price REAL,
        delivery_method TEXT,
        delivery_address TEXT
    )
    """)

   

    conn.commit()
    conn.close()

# -------------------------
# ROUTES
# -------------------------

@app.route("/")
def home():
    user = None

    if "user_id" in session:
        conn = get_db()
        cur = conn.cursor()

        cur.execute("SELECT first_name, loyalty_points FROM user WHERE user_id=?", (session["user_id"],))
        user = cur.fetchone()

        conn.close()

    return render_template("home.html", user=user)


@app.route("/products")
def products():
    conn = get_db()
    cur = conn.cursor()

    cur.execute("SELECT * FROM product")
    products = cur.fetchall()

    conn.close()
    return render_template("products.html", products=products)


@app.route("/add/<int:product_id>")
def add_to_basket(product_id):
    conn = get_db()
    cur = conn.cursor()

    # fake user id = 1 (you’ll fix auth later)
    user_id = 1

    # get or create basket
    cur.execute("SELECT basket_id FROM basket WHERE user_id = ?", (user_id,))
    basket = cur.fetchone()

    if not basket:
        cur.execute("INSERT INTO basket (user_id) VALUES (?)", (user_id,))
        basket_id = cur.lastrowid
    else:
        basket_id = basket[0]

    # add item
    cur.execute("""
    INSERT INTO basket_item (basket_id, product_id, quantity)
    VALUES (?, ?, 1)
    """, (basket_id, product_id))

    conn.commit()
    conn.close()

    return redirect("/basket")


@app.route("/basket")
def basket():
    conn = get_db()
    cur = conn.cursor()

    user_id = 1

    cur.execute("""
    SELECT product.product_name, product.price, basket_item.quantity
    FROM basket_item
    JOIN basket ON basket_item.basket_id = basket.basket_id
    JOIN product ON basket_item.product_id = product.product_id
    WHERE basket.user_id = ?
    """, (user_id,))

    items = cur.fetchall()
    conn.close()

    return render_template("basket.html", items=items)


@app.route("/settings", methods=["POST"])
def settings():
    theme = request.form.get("theme")
    text_size = request.form.get("text_size")

    user_id = session.get("user_id")

    conn = get_db()
    cur = conn.cursor()

    cur.execute("""
    UPDATE user_preferences
    SET theme=?, text_size=?
    WHERE user_id=?
    """, (theme, text_size, user_id))

    conn.commit()
    conn.close()

    return redirect("/")


@app.route("/checkout")
def checkout():
    conn = get_db()
    cur = conn.cursor()

    user_id = 1

    # calculate total
    cur.execute("""
    SELECT SUM(product.price * basket_item.quantity)
    FROM basket_item
    JOIN basket ON basket_item.basket_id = basket.basket_id
    JOIN product ON basket_item.product_id = product.product_id
    WHERE basket.user_id = ?
    """, (user_id,))

    total = cur.fetchone()[0] or 0

    # create order
    cur.execute("""
    INSERT INTO orders (user_id, order_date, total_price, delivery_method, delivery_address)
    VALUES (?, ?, ?, ?, ?)
    """, (user_id, datetime.now(), total, "Delivery", "Sample Address"))

    # clear basket
    cur.execute("DELETE FROM basket_item")

    conn.commit()
    conn.close()

    return redirect("/")

@app.route("/login", methods=["POST"])
def login():
    email = request.form.get("email")
    password = request.form.get("password")

    conn = get_db()
    cur = conn.cursor()

    cur.execute("SELECT user_id, password_hash FROM user WHERE email=?", (email,))
    user = cur.fetchone()

    if not user or user[1] != password:
        flash("Invalid login", "login_error")
        return redirect("/")

    session["user_id"] = user[0]  # THIS is the magic
    return redirect("/")


@app.route("/register", methods=["POST"])
def register():
    data = request.form

    first = data.get("first_name", "").strip()
    last = data.get("last_name", "").strip()
    email = data.get("email", "").strip()
    password = data.get("password", "").strip()
    phone = data.get("phone", "").strip()

    errors = []

    # PRESENCE CHECKS
    if not first:
        errors.append("First name is required")
    if not last:
        errors.append("Last name is required")
    if not email:
        errors.append("Email is required")
    if not password:
        errors.append("Password is required")
    if not phone:
        errors.append("Phone number is required")

    # LENGTH CHECKS
    if len(first) > 50:
        errors.append("First name too long")
    if len(password) < 6:
        errors.append("Password must be at least 6 characters")

    # TYPE / FORMAT CHECKS
    if email and not re.match(r"[^@]+@[^@]+\.[^@]+", email):
        errors.append("Invalid email format")

    if phone and not phone.isdigit():
        errors.append("Phone number must be numeric")

    # DATABASE CHECK
    conn = get_db()
    cur = conn.cursor()

    cur.execute("SELECT * FROM user WHERE email=?", (email,))
    existing = cur.fetchone()

    if existing:
        errors.append("Email already registered")

    # IF ERRORS → STOP
    if errors:
        for e in errors:
            flash(e, "register_error")
        conn.close()
        return redirect("/")

    # INSERT USER
    cur.execute("""
    INSERT INTO user (first_name, last_name, email, password_hash, phone_number, role_id)
    VALUES (?, ?, ?, ?, ?, ?)
    """, (first, last, email, password, phone, 1))

    conn.commit()
    conn.close()

    flash("Account created successfully", "success")
    return redirect("/")


# -------------------------
# RUN
# -------------------------
if __name__ == "__main__":
    init_db()
    app.run(debug=True)