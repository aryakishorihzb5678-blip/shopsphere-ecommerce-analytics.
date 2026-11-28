
import csv
import random
import sqlite3
from datetime import datetime, timedelta

random.seed(42)

# ---------------------------------------------------------------
# STEP 1: Connect to the database and create 6 tables
# ---------------------------------------------------------------
conn = sqlite3.connect("shopsphere.db")
conn.execute("PRAGMA foreign_keys = ON;")

# Delete old tables first so the script can be run again and again
# (child tables are dropped before parent tables)
for table in ["returns", "order_items", "orders", "products", "categories", "customers"]:
    conn.execute("DROP TABLE IF EXISTS " + table + ";")

conn.executescript("""
CREATE TABLE customers (
    customer_id INTEGER PRIMARY KEY,
    first_name TEXT NOT NULL,
    last_name TEXT,
    email TEXT,
    signup_date TEXT NOT NULL,
    city TEXT,
    acquisition_channel TEXT NOT NULL
);

CREATE TABLE categories (
    category_id INTEGER PRIMARY KEY,
    category_name TEXT NOT NULL,
    parent_category_id INTEGER REFERENCES categories(category_id)
);

CREATE TABLE products (
    product_id INTEGER PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE,
    product_name TEXT NOT NULL,
    category_id INTEGER NOT NULL REFERENCES categories(category_id),
    unit_cost REAL NOT NULL,
    list_price REAL NOT NULL
);

CREATE TABLE orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
    order_date TEXT NOT NULL,
    order_status TEXT NOT NULL,
    coupon_code TEXT
);

CREATE TABLE order_items (
    order_item_id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL REFERENCES orders(order_id),
    product_id INTEGER NOT NULL REFERENCES products(product_id),
    quantity INTEGER NOT NULL,
    unit_price REAL NOT NULL,
    discount_pct REAL NOT NULL
);

CREATE TABLE returns (
    return_id INTEGER PRIMARY KEY,
    order_item_id INTEGER NOT NULL REFERENCES order_items(order_item_id),
    return_date TEXT NOT NULL,
    quantity_returned INTEGER NOT NULL,
    return_reason TEXT,
    refund_amount REAL NOT NULL
);
""")
print("Tables created.")

# ---------------------------------------------------------------
# STEP 2: Create fake data
# ---------------------------------------------------------------
channels = ["organic_search", "paid_social", "email", "referral", "marketplace", "direct"]
cities = ["Delhi", "Noida", "Mumbai", "Bengaluru", "Hyderabad", "Pune"]
first_names = ["Aarav", "Priya", "Rohan", "Ananya", "Vikram", "Neha", "Kabir", "Sneha"]
last_names = ["Sharma", "Verma", "Patel", "Singh", "Gupta", "Mehta"]

# ----- customers (500) -----
customers_data = []
signup_dates = {}  # remember each customer's signup date so orders come AFTER it

for cid in range(1, 501):
    fn = random.choice(first_names)
    ln = random.choice(last_names)

    if cid % 12 == 0:
        email = None  # some customers have no email (guest checkout)
    else:
        email = fn.lower() + "." + ln.lower() + str(cid) + "@example.com"

    # every 25th customer re-uses the previous customer's email (duplicate person)
    if cid % 25 == 0 and customers_data[-1][3] is not None:
        email = customers_data[-1][3]

    signup = datetime(2025, 1, 1) + timedelta(days=random.randint(0, 300))
    signup_dates[cid] = signup

    customers_data.append((cid, fn, ln, email, signup.strftime("%Y-%m-%d"),
                           random.choice(cities), random.choice(channels)))

conn.executemany("INSERT INTO customers VALUES (?, ?, ?, ?, ?, ?, ?)", customers_data)

# ----- categories (parent_category_id = None means main category) -----
categories_data = [
    (1, "Electronics", None),
    (2, "Fashion", None),
    (3, "Home & Kitchen", None),
    (4, "Audio & Headphones", 1),
    (5, "Smart Wearables", 1),
    (6, "Men Apparel", 2),
    (7, "Footwear", 2),
    (8, "Cookware", 3),
]
conn.executemany("INSERT INTO categories VALUES (?, ?, ?)", categories_data)

# ----- products -----
products_data = [
    (1, "SKU-101", "Wireless ANC Headphones", 4, 1800.0, 3499.0),
    (2, "SKU-102", "BassBuds Pro Earbuds", 4, 750.0, 1499.0),
    (3, "SKU-103", "FitPulse Smart Watch", 5, 1400.0, 2799.0),
    (4, "SKU-201", "Cotton Oxford Shirt", 6, 450.0, 1199.0),
    (5, "SKU-202", "Slim Stretch Chinos", 6, 600.0, 1499.0),
    (6, "SKU-203", "AeroRun Running Shoes", 7, 1100.0, 2499.0),
    (7, "SKU-301", "Cast Iron Skillet", 8, 650.0, 1399.0),
    (8, "SKU-302", "Non-Stick Cookware Set", 8, 1250.0, 2599.0),
]
conn.executemany("INSERT INTO products VALUES (?, ?, ?, ?, ?, ?)", products_data)

# ----- orders, order_items and returns -----
statuses = ["delivered", "delivered", "delivered", "delivered", "shipped", "cancelled"]
coupon_list = [None, None, "SAVE10", "WELCOME15", "FESTIVE20"]
coupon_discount = {"SAVE10": 10.0, "WELCOME15": 15.0, "FESTIVE20": 20.0}  # each coupon has its own %
reasons = ["Size Issue", "Defective Item", "Changed Mind", "Wrong Item Sent"]

last_date = datetime(2025, 12, 31)

orders_data = []
items_data = []
returns_data = []
item_id = 1
return_id = 1

for oid in range(1, 1501):
    cid = random.randint(1, 500)

    # order date is a random day between the customer's signup date and the end date
    days_available = (last_date - signup_dates[cid]).days
    odate = signup_dates[cid] + timedelta(days=random.randint(0, days_available))

    status = random.choice(statuses)
    coupon = random.choice(coupon_list)
    order_has_return = False

    for i in range(random.randint(1, 3)):
        prod = random.choice(products_data)
        product_id = prod[0]
        list_price = prod[5]
        qty = random.randint(1, 3)

        if coupon is not None:
            disc = coupon_discount[coupon]
        else:
            disc = random.choice([0.0, 0.0, 5.0, 10.0])

        unit_price = round(list_price * random.choice([0.95, 1.0, 1.05]), 2)
        items_data.append((item_id, oid, product_id, qty, unit_price, disc))

        # only delivered orders can be returned (about 14% of items)
        ret_date = odate + timedelta(days=random.randint(3, 18))
        if status == "delivered" and random.random() < 0.14 and ret_date <= last_date:
            ret_qty = random.randint(1, qty)
            refund = round(unit_price * (1 - disc / 100) * ret_qty, 2)
            returns_data.append((return_id, item_id, ret_date.strftime("%Y-%m-%d"),
                                 ret_qty, random.choice(reasons), refund))
            return_id += 1
            order_has_return = True

        item_id += 1

    # if any item was returned, mark the order as "returned"
    if order_has_return:
        status = "returned"

    orders_data.append((oid, cid, odate.strftime("%Y-%m-%d"), status, coupon))

conn.executemany("INSERT INTO orders VALUES (?, ?, ?, ?, ?)", orders_data)
conn.executemany("INSERT INTO order_items VALUES (?, ?, ?, ?, ?, ?)", items_data)
conn.executemany("INSERT INTO returns VALUES (?, ?, ?, ?, ?, ?)", returns_data)
conn.commit()

print("Data inserted:", len(customers_data), "customers,", len(orders_data), "orders,",
      len(items_data), "items,", len(returns_data), "returns.")

# ---------------------------------------------------------------
# STEP 3: SQL business queries
# ---------------------------------------------------------------

# Query 1: Net revenue and profit by MAIN category (self join: category joined to its parent)
print("\n--- 1. NET REVENUE & PROFIT BY MAIN CATEGORY ---")
query1 = """
SELECT COALESCE(parent.category_name, c.category_name) AS main_category,
       COUNT(DISTINCT o.order_id) AS total_orders,
       ROUND(SUM(oi.unit_price * (1 - oi.discount_pct / 100.0) * oi.quantity
                 - COALESCE(r.refund_amount, 0)), 0) AS net_revenue,
       ROUND(SUM(oi.unit_price * (1 - oi.discount_pct / 100.0) * oi.quantity
                 - COALESCE(r.refund_amount, 0)
                 - p.unit_cost * (oi.quantity - COALESCE(r.quantity_returned, 0))), 0) AS net_profit
FROM order_items oi
JOIN orders o ON oi.order_id = o.order_id
JOIN products p ON oi.product_id = p.product_id
JOIN categories c ON p.category_id = c.category_id
LEFT JOIN categories parent ON c.parent_category_id = parent.category_id
LEFT JOIN returns r ON oi.order_item_id = r.order_item_id
WHERE o.order_status <> 'cancelled'
GROUP BY main_category
ORDER BY net_profit DESC;
"""
for row in conn.execute(query1):
    print(f"{row[0]:<16} | Orders: {row[1]:<4} | Net Revenue: Rs.{row[2]:,.0f} | Net Profit: Rs.{row[3]:,.0f}")

# Query 2: Products with the highest return rate (uses a CTE = temporary named result)
print("\n--- 2. TOP 5 HIGH-RETURN PRODUCTS ---")
query2 = """
WITH product_stats AS (
    SELECT p.product_name,
           SUM(oi.quantity) AS units_sold,
           COALESCE(SUM(r.quantity_returned), 0) AS units_returned
    FROM order_items oi
    JOIN orders o ON oi.order_id = o.order_id
    JOIN products p ON oi.product_id = p.product_id
    LEFT JOIN returns r ON oi.order_item_id = r.order_item_id
    WHERE o.order_status <> 'cancelled'
    GROUP BY p.product_name
)
SELECT product_name, units_sold, units_returned,
       ROUND(100.0 * units_returned / units_sold, 1) AS return_rate
FROM product_stats
ORDER BY return_rate DESC, product_name
LIMIT 5;
"""
for row in conn.execute(query2):
    print(f"{row[0]:<25} | Sold: {row[1]:<4} | Returned: {row[2]:<3} | Return Rate: {row[3]}%")

# Query 3: Orders per person by channel.
# Same email = same person, so we count unique emails (customers with no email count as 1 person each).
print("\n--- 3. ORDERS PER PERSON BY ACQUISITION CHANNEL ---")
query3 = """
WITH people AS (
    SELECT customer_id,
           acquisition_channel,
           COALESCE(email, 'guest_' || customer_id) AS person_key
    FROM customers
)
SELECT pe.acquisition_channel,
       COUNT(DISTINCT pe.person_key) AS unique_people,
       COUNT(DISTINCT o.order_id) AS total_orders,
       ROUND(1.0 * COUNT(DISTINCT o.order_id) / COUNT(DISTINCT pe.person_key), 2) AS orders_per_person
FROM people pe
LEFT JOIN orders o ON pe.customer_id = o.customer_id AND o.order_status <> 'cancelled'
GROUP BY pe.acquisition_channel
ORDER BY orders_per_person DESC;
"""
for row in conn.execute(query3):
    print(f"{row[0]:<16} | People: {row[1]:<4} | Orders: {row[2]:<4} | Orders/Person: {row[3]}")

# ---------------------------------------------------------------
# STEP 4: Export one flat CSV for Power BI
# ---------------------------------------------------------------
export_query = """
SELECT oi.order_item_id, o.order_id, o.order_date, o.order_status,
       COALESCE(o.coupon_code, 'No Coupon') AS coupon_code,
       CASE WHEN o.order_status = 'cancelled' THEN 0 ELSE 1 END AS is_valid_sale,
       cu.customer_id, cu.city, cu.acquisition_channel,
       COALESCE(parent.category_name, c.category_name) AS main_category,
       c.category_name AS sub_category,
       p.sku, p.product_name, oi.quantity, oi.unit_price, oi.discount_pct,
       p.unit_cost,
       COALESCE(r.quantity_returned, 0) AS quantity_returned,
       COALESCE(r.refund_amount, 0) AS refund_amount,
       COALESCE(r.return_reason, 'Not Returned') AS return_reason
FROM order_items oi
JOIN orders o ON oi.order_id = o.order_id
JOIN customers cu ON o.customer_id = cu.customer_id
JOIN products p ON oi.product_id = p.product_id
JOIN categories c ON p.category_id = c.category_id
LEFT JOIN categories parent ON c.parent_category_id = parent.category_id
LEFT JOIN returns r ON oi.order_item_id = r.order_item_id
ORDER BY oi.order_item_id;
"""
cursor = conn.execute(export_query)
rows = cursor.fetchall()
column_names = [col[0] for col in cursor.description]

with open("shopsphere_sales.csv", "w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow(column_names)
    writer.writerows(rows)

print("\nExported shopsphere_sales.csv with", len(rows), "rows.")

conn.close()