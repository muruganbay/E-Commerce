from flask import Flask, render_template,request,redirect,session
from werkzeug.security import generate_password_hash, check_password_hash
from database.db import get_db_connection
from datetime import date, datetime
app = Flask(__name__)
app.secret_key = "ecommerce_secure_key_2026"
@app.before_request
def require_login():

    if request.endpoint in ("login", "logout","register", "static"):
        return

    if "admin" not in session:
        return redirect("/login")
@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        username = request.form["username"].strip()
        password = request.form["password"]

        if len(password) < 8:
            return render_template(
                "register.html",
                error="Password must contain at least 8 characters!"
            )

        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute(
            "SELECT admin_id FROM admins WHERE username = %s",
            (username,)
        )

        existing_user = cursor.fetchone()

        if existing_user:
            cursor.close()
            connection.close()

            return render_template(
                "register.html",
                error="Username already exists!"
            )

        hashed_password = generate_password_hash(password)

        cursor.execute("""
            INSERT INTO admins (username, password)
            VALUES (%s, %s)
        """, (username, hashed_password))

        connection.commit()

        cursor.close()
        connection.close()

        return redirect("/login")

    return render_template("register.html")
@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        username = request.form["username"].strip()
        password = request.form["password"]

        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            "SELECT * FROM admins WHERE username = %s",
            (username,)
        )

        admin = cursor.fetchone()

        cursor.close()
        connection.close()

        if admin and check_password_hash(admin["password"], password):

            session["admin"] = username

            return redirect("/")

        else:
            return render_template(
                "login.html",
                error="Invalid Username or Password!"
            )

    return render_template("login.html")
@app.route("/logout")
def logout():

    session.pop("admin", None)

    return redirect("/login")
@app.route("/")
def home():
    if "admin" not in session:
        return redirect("/login")
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    cursor.execute("SELECT COUNT(*) AS total_customers FROM customers")
    customer_count = cursor.fetchone()["total_customers"]

    cursor.execute("SELECT COUNT(*) AS total_products FROM products")
    product_count = cursor.fetchone()["total_products"]

    cursor.execute("SELECT COUNT(*) AS total_orders FROM orders")
    order_count = cursor.fetchone()["total_orders"]

    cursor.execute("""
        SELECT
            COALESCE(SUM(oi.quantity * oi.unit_price), 0) AS total_revenue,
            COALESCE(SUM(oi.quantity * oi.unit_cost), 0) AS total_cost
        FROM orders o
        JOIN order_items oi ON o.order_id = oi.order_id
        WHERE o.order_status = 'Delivered'
    """)

    financial_data = cursor.fetchone()

    total_revenue = float(financial_data["total_revenue"])
    total_profit = total_revenue - float(financial_data["total_cost"])

    cursor.close()
    connection.close()

    return render_template(
        "index.html",
        total_customers=customer_count,
        total_products=product_count,
        total_orders=order_count,
        total_revenue=total_revenue,
        total_profit=total_profit
    )
@app.route("/test-db")
def test_db():
    connection = get_db_connection()
    cursor= connection.cursor()
    cursor.execute("SELECT COUNT(*) FROM customers")
    customer_count = cursor.fetchone()[0]
    cursor.close()
    connection.close()
    return f"Database Connected! Total Customers:{customer_count}"

@app.route("/customers")
def customers():
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    cursor.execute("SELECT * FROM customers")
    customer_data = cursor.fetchall()

    cursor.execute("""
        SELECT
            c.customer_name,
            COALESCE(SUM(oi.quantity * oi.unit_price), 0) AS total_revenue,
            COUNT(DISTINCT o.order_id) AS total_orders
        FROM customers c
        LEFT JOIN orders o
    ON c.customer_id = o.customer_id
        LEFT JOIN order_items oi
            ON o.order_id = oi.order_id
        GROUP BY c.customer_id, c.customer_name
        ORDER BY total_revenue DESC
    """)

    customer_analysis = cursor.fetchall()
    
    cursor.execute("""
        SELECT
            c.customer_name,
            o.order_status,
            COUNT(o.order_id) AS total_orders
        FROM customers c
        LEFT JOIN orders o
            ON c.customer_id = o.customer_id
        GROUP BY c.customer_id, c.customer_name, o.order_status
        ORDER BY c.customer_name
    """)

    customer_status_data = cursor.fetchall()
    
    cursor.execute("""
        SELECT
            (SELECT COUNT(*) FROM customers) AS total_customers,
            (SELECT COUNT(*) FROM orders) AS total_orders,
            (
                SELECT COALESCE(SUM(oi.quantity * oi.unit_price), 0)
                FROM orders o
                JOIN order_items oi ON o.order_id = oi.order_id
            ) AS total_revenue
    """)

    customer_summary = cursor.fetchone()



    cursor.close()
    connection.close()

    return render_template(
        "customers.html",
        customers=customer_data,
        customer_analysis=customer_analysis,
        customer_status_data=customer_status_data,
        customer_summary=customer_summary
    )
@app.route("/add_customer", methods=["GET", "POST"])
def add_customer():

    if request.method == "POST":

        customer_name = request.form["customer_name"]
        email = request.form["email"]
        city = request.form["city"]

        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute(
            "SELECT * FROM customers WHERE email = %s",
            (email,)
        )

        existing_customer = cursor.fetchone()

        if existing_customer:
            cursor.close()
            connection.close()
            return "Email already exists! Please use another email."

        cursor.execute("""
            INSERT INTO customers
            (customer_name, email, city)
            VALUES (%s, %s, %s)
        """, (customer_name, email, city))

        connection.commit()

        cursor.close()
        connection.close()

        return redirect("/customers")

    return render_template("add_customer.html")
@app.route("/add_product", methods=["GET", "POST"])
def add_product():

    if request.method == "POST":
        print("ADD PRODUCT ROUTE HIT")

        product_name = request.form["product_name"]
        category = request.form["category"]
        price = float(request.form["price"])
        cost = float(request.form["cost"])
        stock = int(request.form["stock"])

        if price <= 0:
            return "Price must be greater than zero!"

        if cost < 0:
            return "Cost cannot be negative!"

        if stock < 0:
            return "Stock cannot be negative!"

        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute("""
            INSERT INTO products
            (product_name, category, price, cost, stock)
            VALUES (%s, %s, %s, %s, %s)
        """, (product_name, category, price, cost, stock))

        connection.commit()

        cursor.close()
        connection.close()

        return redirect("/products")

    return render_template("add_product.html")
@app.route("/add_order", methods=["GET", "POST"])
def add_order():

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    if request.method == "POST":

        customer_id = request.form["customer_id"]
        order_date = request.form["order_date"]
        if not order_date:
            return "Order Date is required!"
        selected_date = datetime.strptime(order_date, "%Y-%m-%d").date()

        if selected_date > date.today():
            return "Order Date cannot be in the future!"
        order_status = request.form["order_status"]
        allowed_status = ["Pending", "Shipped", "Delivered"]

        if order_status not in allowed_status:
            return "Invalid Order Status!"

        cursor.execute("""
            INSERT INTO orders
            (customer_id, order_date, order_status)
            VALUES (%s, %s, %s)
        """, (customer_id, order_date, order_status))

        connection.commit()

        cursor.close()
        connection.close()

        return redirect("/orders")

    cursor.execute("SELECT * FROM customers")
    customers = cursor.fetchall()

    cursor.close()
    connection.close()

    return render_template(
        "add_order.html",
        customers=customers
    )
@app.route("/edit_customer/<int:customer_id>", methods=["GET", "POST"])
def edit_customer(customer_id):

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    if request.method == "POST":

        customer_name = request.form["customer_name"]
        email = request.form["email"]
        city = request.form["city"]

        cursor.execute("""
            UPDATE customers
            SET customer_name = %s,
                email = %s,
                city = %s
            WHERE customer_id = %s
        """, (customer_name, email, city, customer_id))

        connection.commit()

        cursor.close()
        connection.close()

        return redirect("/customers")

    cursor.execute(
        "SELECT * FROM customers WHERE customer_id = %s",
        (customer_id,)
    )

    customer = cursor.fetchone()

    cursor.close()
    connection.close()

    if customer is None:
        return "Customer not found", 404

    return render_template(
        "edit_customer.html",
        customer=customer
    )
    
@app.route("/edit_product/<int:product_id>", methods=["GET", "POST"])
def edit_product(product_id):

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    if request.method == "POST":

        product_name = request.form["product_name"]
        category = request.form["category"]
        price = request.form["price"]
        cost = request.form["cost"]
        stock = request.form["stock"]

        cursor.execute("""
            UPDATE products
            SET product_name = %s,
                category = %s,
                price = %s,
                cost = %s,
                stock = %s
            WHERE product_id = %s
        """, (product_name, category, price, cost, stock, product_id))

        connection.commit()

        cursor.close()
        connection.close()

        return redirect("/products")

    cursor.execute(
        "SELECT * FROM products WHERE product_id = %s",
        (product_id,)
    )

    product = cursor.fetchone()

    cursor.close()
    connection.close()

    if product is None:
        return "Product not found", 404

    return render_template("edit_product.html", product=product)
@app.route("/edit_order/<int:order_id>", methods=["GET", "POST"])
def edit_order(order_id):

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    if request.method == "POST":

        customer_id = request.form["customer_id"]
        order_date = request.form["order_date"]
        if not order_date:
            cursor.close()
            connection.close()
            return "Order Date is required!"

        selected_date = datetime.strptime(order_date, "%Y-%m-%d").date()

        if selected_date > date.today():
            cursor.close()
            connection.close()
            return "Order Date cannot be in the future!"
        order_status = request.form["order_status"]
        allowed_status = ["Pending", "Shipped", "Delivered"]

        if order_status not in allowed_status:
            cursor.close()
            connection.close()
            return "Invalid Order Status!"

        cursor.execute("""
            UPDATE orders
            SET customer_id = %s,
                order_date = %s,
                order_status = %s
            WHERE order_id = %s
        """, (customer_id, order_date, order_status, order_id))

        connection.commit()

        cursor.close()
        connection.close()

        return redirect("/orders")

    cursor.execute(
        "SELECT * FROM orders WHERE order_id = %s",
        (order_id,)
    )
    order = cursor.fetchone()

    cursor.execute("SELECT * FROM customers")
    customers = cursor.fetchall()

    cursor.close()
    connection.close()

    if order is None:
        return "Order not found", 404

    return render_template(
        "edit_order.html",
        order=order,
        customers=customers
    )
@app.route("/delete_customer/<int:customer_id>")
def delete_customer(customer_id):

    connection = get_db_connection()
    cursor = connection.cursor()

    cursor.execute(
        "DELETE FROM customers WHERE customer_id = %s",
        (customer_id,)
    )

    connection.commit()

    cursor.close()
    connection.close()

    return redirect("/customers")
@app.route("/delete_product/<int:product_id>")
def delete_product(product_id):

    connection = get_db_connection()
    cursor = connection.cursor()

    cursor.execute(
        "DELETE FROM products WHERE product_id = %s",
        (product_id,)
    )

    connection.commit()

    cursor.close()
    connection.close()

    return redirect("/products")
@app.route("/delete_order/<int:order_id>")
def delete_order(order_id):

    connection = get_db_connection()
    cursor = connection.cursor()

    cursor.execute(
        "DELETE FROM orders WHERE order_id = %s",
        (order_id,)
    )

    connection.commit()

    cursor.close()
    connection.close()

    return redirect("/orders")
@app.route("/products")
def products():
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    cursor.execute("SELECT * FROM products")
    product_data = cursor.fetchall()

    cursor.execute("""
        SELECT
            product_name,
            price
        FROM products
        ORDER BY price DESC
    """)

    product_analysis = cursor.fetchall()
    cursor.execute("""
    SELECT
        category,
        COUNT(*) AS total_products
    FROM products
    GROUP BY category
""")

    category_analysis = cursor.fetchall()
    cursor.execute("""
    SELECT
        MAX(price) AS highest_price,
        MIN(price) AS lowest_price
    FROM products
""")

    price_summary = cursor.fetchone()

    cursor.close()
    connection.close()

    return render_template(
        "products.html",
        products=product_data,
        product_analysis=product_analysis,
        category_analysis=category_analysis,
        price_summary=price_summary
    )

@app.route("/orders")
def orders():
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    cursor.execute("""
        SELECT
            orders.order_id,
            customers.customer_name,
            orders.order_date,
            orders.order_status
        FROM orders
        JOIN customers
        ON orders.customer_id = customers.customer_id
    """)

    order_data = cursor.fetchall()

    cursor.execute("""
        SELECT
            COUNT(*) AS total_orders,
            SUM(CASE WHEN order_status = 'Delivered' THEN 1 ELSE 0 END) AS delivered_orders,
            SUM(CASE WHEN order_status = 'Pending' THEN 1 ELSE 0 END) AS pending_orders,
            SUM(CASE WHEN order_status = 'Shipped' THEN 1 ELSE 0 END) AS shipped_orders
        FROM orders
    """)

    order_summary = cursor.fetchone()

    cursor.execute("""
        SELECT
            order_status,
            COUNT(*) AS total_orders
        FROM orders
        GROUP BY order_status
    """)

    order_status_data = cursor.fetchall()

    cursor.close()
    connection.close()

    return render_template(
        "orders.html",
        orders=order_data,
        order_summary=order_summary,
        order_status_data=order_status_data
    )

@app.route("/sales")
def sales():
    start_date = request.args.get('start_date') or None
    end_date = request.args.get('end_date') or None
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    cursor.execute("""
        SELECT
        oi.item_id,
        o.order_id,
        p.product_name,
        oi.quantity,
        (oi.quantity * oi.unit_price) AS total_amount
    FROM orders o
    JOIN order_items oi
        ON o.order_id = oi.order_id
    JOIN products p
        ON oi.product_id = p.product_id
    WHERE o.order_status = 'Delivered'

    AND (%s IS NULL OR o.order_date >= %s)
AND (%s IS NULL OR o.order_date <= %s)
""", (start_date, start_date, end_date, end_date))

    sales_data = cursor.fetchall()
    cursor.execute("""
    SELECT
        p.product_name,
        SUM(oi.quantity * oi.unit_price) AS revenue
    FROM orders o
    JOIN order_items oi
        ON o.order_id = oi.order_id
    JOIN products p
        ON oi.product_id = p.product_id
    WHERE o.order_status = 'Delivered'
    AND (%s IS NULL OR o.order_date >= %s)
    AND (%s IS NULL OR o.order_date <= %s)
    GROUP BY p.product_name
""", (start_date, start_date, end_date, end_date))

    chart_data = cursor.fetchall()
    cursor.execute("""
    SELECT
        order_status,
        COUNT(*) AS total_orders
    FROM orders
    WHERE (%s IS NULL OR order_date >= %s)
    AND (%s IS NULL OR order_date <= %s)
    GROUP BY order_status
""", (start_date, start_date, end_date, end_date))

    status_data = cursor.fetchall()
    cursor.execute("""
    SELECT
        o.order_date,
        SUM(oi.quantity * oi.unit_price) AS daily_revenue
    FROM orders o
    JOIN order_items oi
        ON o.order_id = oi.order_id
    WHERE o.order_status = 'Delivered'
    AND (%s IS NULL OR o.order_date >= %s)
    AND (%s IS NULL OR o.order_date <= %s)
    GROUP BY o.order_date
    ORDER BY o.order_date
""", (start_date, start_date, end_date, end_date))

    date_sales = cursor.fetchall()
    cursor.execute("""
    SELECT
        DATE_FORMAT(o.order_date, '%Y-%m') AS month,
        SUM(oi.quantity * oi.unit_price) AS monthly_revenue
    FROM orders o
    JOIN order_items oi
        ON o.order_id = oi.order_id
    WHERE o.order_status = 'Delivered'
    AND (%s IS NULL OR o.order_date >= %s)
    AND (%s IS NULL OR o.order_date <= %s)
    GROUP BY DATE_FORMAT(o.order_date, '%Y-%m')
    ORDER BY month
""", (start_date, start_date, end_date, end_date))

    monthly_revenue_data = cursor.fetchall()
    print("MONTHLY DATA:",monthly_revenue_data,flush=True)
    
    cursor.execute("""
    SELECT
        p.product_name,
        SUM(oi.quantity * (oi.unit_price - oi.unit_cost)) AS profit
    FROM orders o
    JOIN order_items oi
        ON o.order_id = oi.order_id
    JOIN products p
        ON oi.product_id = p.product_id
    WHERE o.order_status = 'Delivered'
    AND (%s IS NULL OR o.order_date >= %s)
    AND (%s IS NULL OR o.order_date <= %s)
    GROUP BY p.product_name
    ORDER BY profit DESC
    """, (start_date, start_date, end_date, end_date))

    profit_chart_data = cursor.fetchall()

    
    cursor.execute("""
    SELECT
        SUM(oi.quantity * oi.unit_price) AS total_revenue,
SUM(oi.quantity * oi.unit_cost) AS total_cost
    FROM orders o
    JOIN order_items oi
        ON o.order_id = oi.order_id
    WHERE o.order_status = 'Delivered'
    AND (%s IS NULL OR o.order_date >= %s)
    AND (%s IS NULL OR o.order_date <= %s)
""", (start_date, start_date, end_date, end_date))

    profit_data = cursor.fetchone()

    total_cost = float(profit_data["total_cost"] or 0)
    total_profit = float(profit_data["total_revenue"] or 0) - total_cost
    total_revenue = sum(float(row["total_amount"])for row in sales_data)
    total_orders = len(set(row["order_id"] for row in sales_data))
    total_quantity = sum(row["quantity"] for row in sales_data)
    total_records = len(sales_data)

    cursor.close()
    connection.close()
    

    return render_template("sales.html", sales=sales_data,
                           
                        total_revenue= total_revenue,
                        total_orders=total_orders,
                        
                        total_quantity=total_quantity,
                        total_records=total_records,
                        chart_data=chart_data,
                        profit_chart_data=profit_chart_data,
                        status_data=status_data,
                        date_sales=date_sales,
                        monthly_revenue_data=monthly_revenue_data,
                        start_date=start_date,
                        end_date=end_date,
                        total_cost=total_cost,
                        total_profit=total_profit)
@app.route("/reports")
def reports():
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    cursor.execute("""
        SELECT
            (SELECT COUNT(*) FROM customers) AS total_customers,
            (SELECT COUNT(*) FROM products) AS total_products,
            (SELECT COUNT(*) FROM orders) AS total_orders,
            (
                SELECT COALESCE(SUM(oi.quantity * oi.unit_price), 0)
                FROM orders o
                JOIN order_items oi ON o.order_id = oi.order_id
                WHERE o.order_status = 'Delivered'
            ) AS total_revenue,
            (
                SELECT COALESCE(SUM(oi.quantity * (oi.unit_price - oi.unit_cost)), 0)
                FROM orders o
                JOIN order_items oi ON o.order_id = oi.order_id
                WHERE o.order_status = 'Delivered'
            ) AS total_profit
    """)

    report_summary = cursor.fetchone()

    cursor.close()
    connection.close()

    return render_template(
        "reports.html",
        report_summary=report_summary
    )
@app.errorhandler(404)
def page_not_found(error):
    return render_template("404.html"), 404
@app.errorhandler(500)
def internal_server_error(error):
    return render_template("500.html"), 500
if __name__ == "__main__":
    app.run(debug=True)