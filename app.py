from flask import Flask, render_template, request, redirect, url_for, flash, session
import mysql.connector
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import date
import os
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = "mealbridge_secret_key"

app.config["UPLOAD_FOLDER"] = os.path.join("static", "images")


# MySQL Database Connection
def get_db_connection():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="alna@2006",
        database="mealbridge_db"
    )


# Home Page
@app.route("/")
def home():
    return render_template("index.html")


# Registration
@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        full_name = request.form.get("full_name")
        email = request.form.get("email")
        phone = request.form.get("phone")
        role = request.form.get("role")
        password = request.form.get("password")
        confirm_password = request.form.get("confirm_password")

        if password != confirm_password:
            flash("Passwords do not match!")
            return redirect(url_for("register"))

        # Public registration is only for donors and receivers
        if role not in ["donor", "receiver"]:
            flash("Invalid registration role!")
            return redirect(url_for("register"))

        hashed_password = generate_password_hash(password)

        conn = None
        cursor = None

        try:
            conn = get_db_connection()
            cursor = conn.cursor()

            query = """
                INSERT INTO users
                (full_name, email, phone, role, password_hash)
                VALUES (%s, %s, %s, %s, %s)
            """

            values = (
                full_name,
                email,
                phone,
                role,
                hashed_password
            )

            cursor.execute(query, values)

            # Get newly registered user's ID
            new_user_id = cursor.lastrowid

            # Prepare notification details
            if role == "donor":
                role_name = "Food Provider"
            else:
                role_name = "Customer"

            title = "New User Registration"
            message = (
                f"{full_name} registered as a new {role_name}. "
                f"Email: {email}"
            )

            # Save notification for admin
            cursor.execute("""
                INSERT INTO admin_notifications
                (title, message, notification_type, related_id)
                VALUES (%s, %s, %s, %s)
            """, (
                title,
                message,
                "new_user",
                new_user_id
            ))

            conn.commit()

            flash("Registration Successful! Please login.")
            return redirect(url_for("login"))

        except mysql.connector.IntegrityError:
            if conn:
                conn.rollback()
            flash("This email is already registered!")

        except mysql.connector.Error as error:
            if conn:
                conn.rollback()
            flash("Database error. Please try again.")
            print("Registration Error:", error)

        finally:
            if cursor:
                cursor.close()

            if conn and conn.is_connected():
                conn.close()

    return render_template("register.html")


# Login
@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get("email")
        password = request.form.get("password")

        conn = None
        cursor = None

        try:
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)

            cursor.execute(
                "SELECT * FROM users WHERE email = %s",
                (email,)
            )

            user = cursor.fetchone()

            if user and check_password_hash(user["password_hash"], password):

                session["user_id"] = user["id"]
                session["user_role"] = user["role"]
                session["user_name"] = user["full_name"]

                flash("Login successful! Welcome to MealBridge.")

                if user["role"] == "donor":
                    return redirect(url_for("donor_dashboard"))

                elif user["role"] == "receiver":
                    return redirect(url_for("receiver_dashboard"))

                elif user["role"] == "admin":
                    return redirect(url_for("admin_dashboard"))

                else:
                    flash("Invalid user role!")
                    return redirect(url_for("login"))

            else:
                flash("Invalid email or password!")

        except mysql.connector.Error as error:
            flash("Database connection error.")
            print("Database error:", error)

        finally:
            if cursor:
                cursor.close()

            if conn and conn.is_connected():
                conn.close()

    return render_template("login.html")


# Admin Dashboard
@app.route("/admin_dashboard")
def admin_dashboard():

    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("user_role") != "admin":
        flash("Access denied! Admin only.")
        return redirect(url_for("login"))

    conn = None
    cursor = None

    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute("""
            SELECT COUNT(*) AS total_users
            FROM users
        """)
        total_users = cursor.fetchone()["total_users"]

        cursor.execute("""
            SELECT COUNT(*) AS total_donors
            FROM users
            WHERE role = 'donor'
        """)
        total_donors = cursor.fetchone()["total_donors"]

        cursor.execute("""
            SELECT COUNT(*) AS total_customers
            FROM users
            WHERE role = 'receiver'
        """)
        total_customers = cursor.fetchone()["total_customers"]

        cursor.execute("""
            SELECT COUNT(*) AS total_food
            FROM donations
        """)
        total_food = cursor.fetchone()["total_food"]

        cursor.execute("""
            SELECT COUNT(*) AS total_orders
            FROM orders
        """)
        total_orders = cursor.fetchone()["total_orders"]

        # Get latest admin notifications
        cursor.execute("""
            SELECT *
            FROM admin_notifications
            ORDER BY created_at DESC
            LIMIT 10
        """)
        notifications = cursor.fetchall()

        # Count unread notifications
        cursor.execute("""
            SELECT COUNT(*) AS unread_count
            FROM admin_notifications
            WHERE is_read = FALSE
        """)
        unread_count = cursor.fetchone()["unread_count"]

        return render_template(
            "admin_dashboard.html",
            total_users=total_users,
            total_donors=total_donors,
            total_customers=total_customers,
            total_food=total_food,
            total_orders=total_orders,
            notifications=notifications,
            unread_count=unread_count
        )

    except mysql.connector.Error as error:
        print("Admin Dashboard Error:", error)
        flash("Unable to load dashboard information.")
        return render_template("admin_dashboard.html")

    finally:
        if cursor:
            cursor.close()

        if conn and conn.is_connected():
            conn.close()


# Admin - View All Users
@app.route("/admin/users")
def admin_users():

    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("user_role") != "admin":
        flash("Access denied! Admin only.")
        return redirect(url_for("login"))

    conn = None
    cursor = None

    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute("""
            SELECT id, full_name, email, phone, role, created_at
            FROM users
            ORDER BY created_at DESC
        """)

        users = cursor.fetchall()

        return render_template(
            "admin_users.html",
            users=users
        )

    except mysql.connector.Error as error:
        print("Admin Users Error:", error)
        flash("Unable to load users.")
        return redirect(url_for("admin_dashboard"))

    finally:
        if cursor:
            cursor.close()

        if conn and conn.is_connected():
            conn.close()

            
# Donor Dashboard
@app.route("/donor_dashboard")
def donor_dashboard():

    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("user_role") != "donor":
        return redirect(url_for("login"))

    return render_template("donor_dashboard.html")


# My Listed Food
@app.route("/my_listed_food")
def my_listed_food():

    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("user_role") != "donor":
        return redirect(url_for("login"))

    conn = None
    cursor = None

    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute("""
            UPDATE donations
            SET status = 'expired'
            WHERE expiry_date < CURDATE()
            AND status = 'available'
        """)
        conn.commit()

        cursor.execute("""
            SELECT *
            FROM donations
            WHERE donor_id = %s
            ORDER BY created_at DESC
        """, (session["user_id"],))

        foods = cursor.fetchall()

        return render_template("my_listed_food.html", foods=foods)

    except mysql.connector.Error as error:
        print("My Listed Food Error:", error)
        flash("Unable to load your listed food.")

    finally:
        if cursor:
            cursor.close()

        if conn and conn.is_connected():
            conn.close()

    return redirect(url_for("donor_dashboard"))


# Add Surplus Food
@app.route("/add_food", methods=["GET", "POST"])
def add_food():

    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("user_role") != "donor":
        return redirect(url_for("login"))

    if request.method == "POST":

        food_name = request.form.get("food_name")
        quantity = request.form.get("quantity")
        food_type = request.form.get("food_type")
        expiry_date = request.form.get("expiry_date")
        pickup_location = request.form.get("pickup_location")
        original_price = request.form.get("original_price")
        discounted_price = request.form.get("discounted_price")
        description = request.form.get("description")

        # Expiry Date Validation
        try:
            expiry_date_obj = date.fromisoformat(expiry_date)

            if expiry_date_obj < date.today():
                flash("Expiry date cannot be in the past!")
                return redirect(url_for("add_food"))

        except (ValueError, TypeError):
            flash("Please enter a valid expiry date!")
            return redirect(url_for("add_food"))

        # Price Validation
        try:
            original_price = float(original_price)
            discounted_price = float(discounted_price)

            if original_price <= 0 or discounted_price <= 0:
                flash("Prices must be greater than zero!")
                return redirect(url_for("add_food"))

            if discounted_price >= original_price:
                flash("Discounted price must be lower than original price!")
                return redirect(url_for("add_food"))

        except (ValueError, TypeError):
            flash("Please enter valid prices!")
            return redirect(url_for("add_food"))

        image = request.files.get("food_image")

        if not image or image.filename == "":
            flash("Please upload a food image!")
            return redirect(url_for("add_food"))

        allowed_extensions = {"png", "jpg", "jpeg", "webp"}

        if "." not in image.filename:
            flash("Please upload a valid image!")
            return redirect(url_for("add_food"))

        extension = image.filename.rsplit(".", 1)[-1].lower()

        if extension not in allowed_extensions:
            flash("Please upload a valid image!")
            return redirect(url_for("add_food"))

        os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

        filename = secure_filename(image.filename)
        image_path = os.path.join(app.config["UPLOAD_FOLDER"], filename)

        image.save(image_path)

        image_url = "images/" + filename

        conn = None
        cursor = None

        try:
            conn = get_db_connection()
            cursor = conn.cursor()

            query = """
                INSERT INTO donations
                (donor_id, food_name, quantity, food_type, expiry_date,
                 pickup_location, original_price, discounted_price,
                 image_url, description)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """

            values = (
                session["user_id"], food_name, quantity, food_type,
                expiry_date_obj, pickup_location, original_price,
                discounted_price, image_url, description
            )

            cursor.execute(query, values)
            conn.commit()

            flash("Food added successfully!")
            return redirect(url_for("donor_dashboard"))

        except mysql.connector.Error as error:
            if conn:
                conn.rollback()

            flash("Unable to add food. Please try again.")
            print("Database error:", error)

        finally:
            if cursor:
                cursor.close()

            if conn and conn.is_connected():
                conn.close()

    return render_template("add_food.html")


# Available Food
@app.route("/available_food")
def available_food():

    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("user_role") != "receiver":
        return redirect(url_for("login"))

    conn = None
    cursor = None

    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(""" UPDATE donations SET status = 'expired' WHERE expiry_date < CURDATE() AND status = 'available' """)
        conn.commit()

        query = """
            SELECT * FROM donations
            WHERE status = 'available'
            AND expiry_date >= CURDATE()
            ORDER BY created_at DESC
        """

        cursor.execute(query)
        foods = cursor.fetchall()

        return render_template("available_food.html", foods=foods)

    except mysql.connector.Error as error:
        print("Database error:", error)
        flash("Unable to load food items.")

    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()

    return redirect(url_for("receiver_dashboard"))


# Receiver Dashboard
@app.route("/receiver_dashboard")
def receiver_dashboard():

    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("user_role") != "receiver":
        return redirect(url_for("login"))

    return render_template("receiver_dashboard.html")


# Place Order
@app.route("/place_order/<int:food_id>", methods=["GET", "POST"])
def place_order(food_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("user_role") != "receiver":
        return redirect(url_for("login"))

    conn = None
    cursor = None

    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        if request.method == "POST":

            quantity = int(request.form.get("quantity", 0))
            delivery_phone = request.form.get("delivery_phone", "").strip()
            delivery_address = request.form.get("delivery_address", "").strip()
            current_location = request.form.get("current_location", "").strip()
            payment_method = request.form.get("payment_method", "").strip()

            # Validate mobile number
            if not (len(delivery_phone) == 10 and
                    delivery_phone.isdigit() and
                    delivery_phone[0] in "6789"):
                flash("Please enter a valid mobile number!")
                return redirect(url_for("place_order", food_id=food_id))

            # Validate delivery address
            if not delivery_address:
                flash("Please enter your delivery address!")
                return redirect(url_for("place_order", food_id=food_id))

            # Validate payment method
            if payment_method not in ["UPI", "COD"]:
                flash("Please select a payment method!")
                return redirect(url_for("place_order", food_id=food_id))

            if quantity <= 0:
                flash("Please enter a valid quantity!")
                return redirect(url_for("place_order", food_id=food_id))

            # Lock food row
            cursor.execute("""
                SELECT * FROM donations
                WHERE id = %s
                AND status = 'available'
                AND expiry_date >= CURDATE()
                FOR UPDATE
            """, (food_id,))

            food = cursor.fetchone()

            if not food:
                conn.rollback()
                flash("Food is no longer available!")
                return redirect(url_for("available_food"))

            available_stock = int(food["quantity"])

            if quantity > available_stock:
                conn.rollback()
                flash(f"Only {available_stock} items are available!")
                return redirect(url_for("place_order", food_id=food_id))

            total_amount = quantity * float(food["discounted_price"])

            # Save order details
            cursor.execute("""
                INSERT INTO orders
                (
                    donation_id,
                    customer_id,
                    quantity,
                    total_amount,
                    delivery_phone,
                    delivery_address,
                    current_location,
                    payment_method,
                    status
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                food_id,
                session["user_id"],
                quantity,
                total_amount,
                delivery_phone,
                delivery_address,
                current_location or None,
                payment_method,
                "confirmed"
            ))

            # Update food stock
            remaining_stock = available_stock - quantity

            new_status = "sold_out" if remaining_stock == 0 else "available"

            cursor.execute("""
                UPDATE donations
                SET quantity = %s, status = %s
                WHERE id = %s
            """, (remaining_stock, new_status, food_id))

            conn.commit()

            flash("Order confirmed successfully!")
            return redirect(url_for("my_orders"))

        # Load food details
        cursor.execute("""
            SELECT * FROM donations
            WHERE id = %s
            AND status = 'available'
            AND expiry_date >= CURDATE()
            AND CAST(quantity AS UNSIGNED) > 0
        """, (food_id,))

        food = cursor.fetchone()

        if not food:
            flash("Food is no longer available!")
            return redirect(url_for("available_food"))

        return render_template("place_order.html", food=food)

    except (mysql.connector.Error, ValueError) as error:

        if conn:
            conn.rollback()

        print("Order error:", error)
        flash("Unable to place order. Please try again.")

        return redirect(url_for("available_food"))

    finally:

        if cursor:
            cursor.close()

        if conn and conn.is_connected():
            conn.close()

            
   # My Orders
@app.route("/my_orders")
def my_orders():

    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("user_role") != "receiver":
        return redirect(url_for("login"))


    conn = None
    cursor = None

    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        query = """
            SELECT orders.*, donations.food_name, donations.image_url
            FROM orders
            JOIN donations ON orders.donation_id = donations.id
            WHERE orders.customer_id = %s
            ORDER BY orders.order_date DESC
        """

        cursor.execute(query, (session["user_id"],))
        orders = cursor.fetchall()

        return render_template("my_orders.html", orders=orders)

    except mysql.connector.Error as error:
        print("My Orders Error:", error)
        flash("Unable to load your orders.")

    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()

    return redirect(url_for("receiver_dashboard"))

 # My Addresses
@app.route("/my_addresses")
def my_addresses():

    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("user_role") != "receiver":
        return redirect(url_for("login"))

    conn = None
    cursor = None

    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute("""
            SELECT *
            FROM addresses
            WHERE user_id = %s
            ORDER BY is_default DESC, created_at DESC
        """, (session["user_id"],))

        addresses = cursor.fetchall()

        return render_template(
            "my_addresses.html",
            addresses=addresses
        )

    except mysql.connector.Error as error:
        print("My Addresses Error:", error)
        flash("Unable to load your addresses.")

    finally:
        if cursor:
            cursor.close()

        if conn and conn.is_connected():
            conn.close()

    return redirect(url_for("receiver_dashboard"))

# Add New Address
@app.route("/add_address", methods=["GET", "POST"])
def add_address():

    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("user_role") != "receiver":
        return redirect(url_for("login"))

    if request.method == "POST":

        address_label = request.form.get("address_label")
        recipient_name = request.form.get("recipient_name")
        phone = request.form.get("phone")
        house_name = request.form.get("house_name")
        street = request.form.get("street")
        area = request.form.get("area")
        city = request.form.get("city")
        district = request.form.get("district")
        state = request.form.get("state")
        pincode = request.form.get("pincode")

        is_default = request.form.get("is_default") == "on"

        conn = None
        cursor = None

        try:
            conn = get_db_connection()
            cursor = conn.cursor()

            # Check whether this is the first address
            cursor.execute("""
                SELECT COUNT(*) FROM addresses
                WHERE user_id = %s
            """, (session["user_id"],))

            address_count = cursor.fetchone()[0]

            if address_count == 0:
                is_default = True

            if is_default:
                cursor.execute("""
                    UPDATE addresses
                    SET is_default = FALSE
                    WHERE user_id = %s
                """, (session["user_id"],))

            cursor.execute("""
                INSERT INTO addresses
                (
                    user_id, address_label, recipient_name,
                    phone, house_name, street, area,
                    city, district, state, pincode, is_default
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s,
                        %s, %s, %s, %s, %s)
            """, (
                session["user_id"],
                address_label,
                recipient_name,
                phone,
                house_name,
                street,
                area,
                city,
                district,
                state,
                pincode,
                is_default
            ))

            conn.commit()

            flash("Address saved successfully!")
            return redirect(url_for("my_addresses"))

        except mysql.connector.Error as error:
            if conn:
                conn.rollback()

            print("Add Address Error:", error)
            flash("Unable to save address.")

        finally:
            if cursor:
                cursor.close()

            if conn and conn.is_connected():
                conn.close()

    return render_template("add_address.html")


# Logout
@app.route("/logout")
def logout():

    session.clear()
    flash("You have been logged out successfully.")

    return redirect(url_for("home"))


# Run Application
if __name__ == "__main__":
    app.run(debug=True)