
import os
from flask import Flask, render_template, request
import mysql.connector
from mysql.connector import Error

app = Flask(__name__)

DB_CONFIG = {
    "host": os.environ.get("DB_HOST"),
    "user": os.environ.get("DB_USER"),
    "password": os.environ.get("DB_PASSWORD"),
    "database": os.environ.get("DB_NAME", "pharmacy_db"),
    "port": int(os.environ.get("DB_PORT", "4000")),
    "ssl_verify_cert": True,
    "ssl_verify_identity": True
}


def get_db_connection():
    return mysql.connector.connect(**DB_CONFIG)


@app.route("/")
def home():
    sql = "SELECT 'Pharmacy Management System' AS welcome;"
    return render_template("index.html", sql=sql)


@app.route("/add_supplier", methods=["GET", "POST"])
def add_supplier():
    sql = "INSERT INTO Suppliers (name, phone) VALUES (%s, %s);"

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        phone = request.form.get("phone", "").strip()

        if not name:
            return render_template(
                "message.html",
                title="Invalid input",
                message="Supplier name is required.",
                sql=sql
            )

        con = get_db_connection()
        cursor = con.cursor()

        try:
            cursor.execute(sql, (name, phone or None))
            con.commit()

            return render_template(
                "message.html",
                title="Success",
                message="Supplier added successfully!",
                sql=sql
            )

        except Error as e:
            con.rollback()
            return render_template(
                "message.html",
                title="Database error",
                message=str(e),
                sql=sql
            )

        finally:
            cursor.close()
            con.close()

    return render_template("add_supplier.html", sql=sql)


@app.route("/suppliers")
def suppliers():
    sql = "SELECT supplier_id, name, phone FROM Suppliers ORDER BY supplier_id;"

    con = get_db_connection()
    cursor = con.cursor()

    try:
        cursor.execute(sql)
        rows = cursor.fetchall()

        return render_template(
            "suppliers.html",
            suppliers=rows,
            sql=sql
        )

    finally:
        cursor.close()
        con.close()


@app.route("/add_medicine", methods=["GET", "POST"])
def add_medicine():
    sql = (
        "INSERT INTO Medicines "
        "(name, price, stock, expiry_date, supplier_id) "
        "VALUES (%s, %s, %s, %s, %s);"
    )

    con = get_db_connection()
    cursor = con.cursor()

    try:
        if request.method == "POST":
            name = request.form.get("name", "").strip()
            price = request.form.get("price", "")
            stock = request.form.get("stock", "")
            expiry_date = request.form.get("expiry_date", "")
            supplier_id = request.form.get("supplier_id", "")

            if not all([name, price, stock, expiry_date, supplier_id]):
                return render_template(
                    "message.html",
                    title="Invalid input",
                    message="Please fill in all medicine fields.",
                    sql=sql
                )

            cursor.execute(
                sql,
                (name, price, stock, expiry_date, supplier_id)
            )

            con.commit()

            return render_template(
                "message.html",
                title="Success",
                message="Medicine added successfully!",
                sql=sql
            )

        supplier_sql = (
            "SELECT supplier_id, name FROM Suppliers ORDER BY name;"
        )

        cursor.execute(supplier_sql)
        supplier_rows = cursor.fetchall()

        return render_template(
            "add_medicine.html",
            suppliers=supplier_rows,
            sql=sql + "\n\n" + supplier_sql
        )

    except Error as e:
        con.rollback()

        return render_template(
            "message.html",
            title="Database error",
            message=str(e),
            sql=sql
        )

    finally:
        cursor.close()
        con.close()


@app.route("/medicines")
def medicines():
    sql = """
SELECT m.medicine_id, m.name, m.price, m.stock, m.expiry_date,
       s.name AS supplier_name
FROM Medicines m
JOIN Suppliers s ON m.supplier_id = s.supplier_id
ORDER BY m.name;
"""

    con = get_db_connection()
    cursor = con.cursor()

    try:
        cursor.execute(sql)
        rows = cursor.fetchall()

        return render_template(
            "medicines.html",
            medicines=rows,
            sql=sql
        )

    finally:
        cursor.close()
        con.close()


@app.route("/new_sale", methods=["GET", "POST"])
def new_sale():
    select_sql = (
        "SELECT medicine_id, name, price, stock "
        "FROM Medicines ORDER BY name;"
    )

    insert_sale_sql = (
        "INSERT INTO Sales (sale_date) VALUES (CURRENT_TIMESTAMP);"
    )

    insert_item_sql = (
        "INSERT INTO Sale_Items (sale_id, medicine_id, quantity) "
        "VALUES (%s, %s, %s);"
    )

    check_stock_sql = (
        "SELECT stock FROM Medicines "
        "WHERE medicine_id = %s FOR UPDATE;"
    )

    update_stock_sql = (
        "UPDATE Medicines SET stock = stock - %s "
        "WHERE medicine_id = %s;"
    )

    con = get_db_connection()
    cursor = con.cursor()

    try:
        if request.method == "POST":
            medicine_ids = request.form.getlist("medicine_id")
            quantities = request.form.getlist("quantity")

            items = {}

            for medicine_id, quantity in zip(medicine_ids, quantities):
                if medicine_id and quantity:
                    medicine_id = int(medicine_id)
                    quantity = int(quantity)

                    if quantity <= 0:
                        raise ValueError(
                            "Quantity must be greater than zero."
                        )

                    items[medicine_id] = (
                        items.get(medicine_id, 0) + quantity
                    )

            if not items:
                raise ValueError(
                    "Please add at least one medicine to the sale."
                )

            con.start_transaction()

            for medicine_id, quantity in items.items():
                cursor.execute(check_stock_sql, (medicine_id,))
                result = cursor.fetchone()

                if result is None:
                    raise ValueError(
                        "Selected medicine does not exist."
                    )

                if result[0] < quantity:
                    raise ValueError(
                        "Not enough stock available for medicine ID "
                        + str(medicine_id)
                    )

            cursor.execute(insert_sale_sql)
            sale_id = cursor.lastrowid

            for medicine_id, quantity in items.items():
                cursor.execute(
                    insert_item_sql,
                    (sale_id, medicine_id, quantity)
                )

                cursor.execute(
                    update_stock_sql,
                    (quantity, medicine_id)
                )

            con.commit()

            sale_sql = (
                insert_sale_sql + "\n"
                + check_stock_sql + "\n"
                + insert_item_sql + "\n"
                + update_stock_sql
            )

            return render_template(
                "message.html",
                title="Sale completed",
                message=(
                    f"Sale #{sale_id} was saved successfully. "
                    "Medicine stock has been updated successfully."
                ),
                sql=sale_sql
            )

        cursor.execute(select_sql)
        medicine_rows = cursor.fetchall()

        return render_template(
            "new_sale.html",
            medicines=medicine_rows,
            sql=select_sql + "\n\n" + insert_sale_sql + "\n" + insert_item_sql
        )

    except ValueError as e:
        con.rollback()

        return render_template(
            "message.html",
            title="Invalid sale",
            message=str(e),
            sql=check_stock_sql + "\n" + insert_item_sql
        )

    except Error as e:
        con.rollback()

        return render_template(
            "message.html",
            title="Sale could not be completed",
            message=str(e),
            sql=insert_sale_sql + "\n" + insert_item_sql
        )

    finally:
        cursor.close()
        con.close()


@app.route("/alerts")
def alerts():
    low_stock_sql = (
        "SELECT medicine_id, name, stock FROM Medicines "
        "WHERE stock < 10 ORDER BY stock;"
    )

    expiry_sql = (
        "SELECT medicine_id, name, expiry_date FROM Medicines "
        "WHERE expiry_date BETWEEN CURDATE() "
        "AND DATE_ADD(CURDATE(), INTERVAL 30 DAY) "
        "ORDER BY expiry_date;"
    )

    con = get_db_connection()
    cursor = con.cursor()

    try:
        cursor.execute(low_stock_sql)
        low_stock = cursor.fetchall()

        cursor.execute(expiry_sql)
        expiring = cursor.fetchall()

        return render_template(
            "alerts.html",
            low_stock=low_stock,
            expiring=expiring,
            sql=low_stock_sql + "\n\n" + expiry_sql
        )

    finally:
        cursor.close()
        con.close()


if __name__ == "__main__":
    app.run(debug=True)
