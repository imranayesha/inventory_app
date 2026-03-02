from flask import Flask, render_template, request, redirect, session
from werkzeug.security import check_password_hash
import sqlite3

app = Flask(__name__)
app.secret_key = "inventory_secret_key_2026"

# ------------------ LICENSE CHECK ------------------
def check_license():
    conn = sqlite3.connect("database.db")
    cursor = conn.cursor()

    cursor.execute("SELECT license_key FROM license LIMIT 1")
    data = cursor.fetchone()

    conn.close()

    return data is not None

# ---------------- DATABASE INITIALIZATION ----------------

def init_db():
    conn = sqlite3.connect("database.db")
    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS license(
        id INTEGER PRIMARY KEY,
        license_key TEXT
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS products(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        purchase_price REAL,
        selling_price REAL,
        stock INTEGER
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS sales(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        product_id INTEGER,
        quantity INTEGER,
        selling_price REAL,
        total_amount REAL,
        profit REAL,
        date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS expenses(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        category TEXT,
        amount REAL,
        note TEXT,
        date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE,
        password TEXT,
        role TEXT
    )
    """)

    conn.commit()
    conn.close()

init_db()

# ---------------- LOGIN ----------------

@app.route("/login", methods=["GET","POST"])
def login():

    conn = sqlite3.connect("database.db")
    cursor = conn.cursor()

    if request.method == "POST":

        username = request.form["username"]
        password = request.form["password"]

        cursor.execute(
            "SELECT password, role FROM users WHERE username=?",
            (username,)
        )

        user = cursor.fetchone()

        if user and check_password_hash(user[0], password):

            session["user"] = username
            session["role"] = user[1]

            conn.close()
            return redirect("/")

        conn.close()
        return "Invalid username or password"

    return render_template("login.html")

# ---------------- DASHBOARD ----------------

@app.route("/")
def home():

    if not check_license():
        return "Software not activated. Contact developer."

    if "user" not in session:
        return redirect("/login")

    conn = sqlite3.connect("database.db")
    cursor = conn.cursor()

    total_products = cursor.execute(
        "SELECT COUNT(*) FROM products"
    ).fetchone()[0] or 0

    total_stock = cursor.execute(
        "SELECT SUM(stock) FROM products"
    ).fetchone()[0] or 0

    total_revenue = cursor.execute(
        "SELECT SUM(total_amount) FROM sales"
    ).fetchone()[0] or 0

    total_profit = cursor.execute(
        "SELECT SUM(profit) FROM sales"
    ).fetchone()[0] or 0

    total_expenses = cursor.execute(
        "SELECT SUM(amount) FROM expenses"
    ).fetchone()[0] or 0

    net_profit = total_profit - total_expenses

    low_stock_products = cursor.execute(
        "SELECT name, stock FROM products WHERE stock < 5"
    ).fetchall()

    conn.close()

    return render_template(
        "dashboard.html",
        total_products=total_products,
        total_stock=total_stock,
        total_revenue=total_revenue,
        total_profit=total_profit,
        total_expenses=total_expenses,
        net_profit=net_profit,
        low_stock_products=low_stock_products
    )

# ---------------- LOGOUT ----------------

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")

# ---------------- PRODUCTS ----------------

@app.route("/products")
def products():

    conn = sqlite3.connect("database.db")
    cursor = conn.cursor()

    products = cursor.execute("SELECT * FROM products").fetchall()

    conn.close()

    return render_template("products.html", products=products)

# ---------------- ADD PRODUCT ----------------

@app.route("/add_product", methods=["GET","POST"])
def add_product():

    if request.method == "POST":

        conn = sqlite3.connect("database.db")
        cursor = conn.cursor()

        cursor.execute("""
        INSERT INTO products(name,purchase_price,selling_price,stock)
        VALUES(?,?,?,?)
        """,(
            request.form["name"],
            request.form["purchase_price"],
            request.form["selling_price"],
            request.form["stock"]
        ))

        conn.commit()
        conn.close()

        return redirect("/products")

    return render_template("add_product.html")

# ---------------- SALES ----------------

@app.route("/sales", methods=["GET","POST"])
def sales():

    conn = sqlite3.connect("database.db")
    cursor = conn.cursor()

    products = cursor.execute("SELECT * FROM products").fetchall()

    if request.method == "POST":

        product_id = request.form["product_id"]
        quantity = int(request.form["quantity"])

        product = cursor.execute(
            "SELECT purchase_price,selling_price,stock FROM products WHERE id=?",
            (product_id,)
        ).fetchone()

        purchase_price, selling_price, stock = product

        if quantity > stock:
            return "Not enough stock!"

        total_amount = selling_price * quantity
        profit = (selling_price - purchase_price) * quantity
        new_stock = stock - quantity

        cursor.execute("""
        INSERT INTO sales(product_id,quantity,selling_price,total_amount,profit)
        VALUES(?,?,?,?,?)
        """,(product_id,quantity,selling_price,total_amount,profit))

        cursor.execute(
            "UPDATE products SET stock=? WHERE id=?",
            (new_stock,product_id)
        )

        conn.commit()
        conn.close()

        return redirect("/products")

    conn.close()

    return render_template("sales.html", products=products)

# ---------------- Sales History ----------------
@app.route("/sales_history")
def sales_history():

    conn = sqlite3.connect("database.db")
    cursor = conn.cursor()

    cursor.execute("""
        SELECT sales.id, products.name, sales.quantity,
               sales.total_amount, sales.profit, sales.date
        FROM sales
        JOIN products ON sales.product_id = products.id
        ORDER BY sales.date DESC
    """)

    sales = cursor.fetchall()
    conn.close()

    return render_template("sales_history.html", sales=sales)
# ---------------- EXPENSES ----------------

@app.route("/expenses", methods=["GET","POST"])
def expenses():

    conn = sqlite3.connect("database.db")
    cursor = conn.cursor()

    if request.method == "POST":

        cursor.execute("""
        INSERT INTO expenses(category,amount,note)
        VALUES(?,?,?)
        """,(
            request.form["category"],
            request.form["amount"],
            request.form["note"]
        ))

        conn.commit()

    expenses = cursor.execute(
        "SELECT * FROM expenses ORDER BY date DESC"
    ).fetchall()

    conn.close()

    return render_template("expenses.html", expenses=expenses)

# ---------------- SEARCH ----------------

@app.route("/products/search")
def search_products():

    keyword = request.args.get("q","")

    conn = sqlite3.connect("database.db")
    cursor = conn.cursor()

    products = cursor.execute("""
    SELECT * FROM products
    WHERE name LIKE ?
    """,(f"%{keyword}%",)).fetchall()

    conn.close()

    return render_template("products.html", products=products)

# ---------------- BACKUP DATABASE ----------------

@app.route("/backup")
def backup_database():

    import shutil

    shutil.copy("database.db", "database_backup.db")

    return render_template(
        "message.html",
        message="Backup completed successfully!"
    )

# ---------------- RESTORE DATABASE ----------------

@app.route("/restore")
def restore_database():

    import os
    import shutil

    if os.path.exists("database_backup.db"):
        shutil.copy("database_backup.db", "database.db")

        return render_template(
            "message.html",
            message="Database restored successfully!"
        )

    return render_template(
        "message.html",
        message="Backup file not found!"
    )   

# ---------------- Excel Export Route ----------------
import pandas as pd
from flask import send_file

@app.route("/export_excel")
def export_excel():

    conn = sqlite3.connect("database.db")

    df = pd.read_sql_query("SELECT * FROM products", conn)

    conn.close()

    file_name = "products_export.xlsx"

    df.to_excel(file_name, index=False)

    return send_file(
        file_name,
        as_attachment=True
    )
# ---------------- RUN APP ----------------

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)