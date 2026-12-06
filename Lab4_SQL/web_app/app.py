import io
import re
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, jsonify, session, send_file
import psycopg2
from openpyxl import Workbook

app = Flask(__name__)
app.secret_key = "dev-secret-key-level3"

USERS = {
    "admin": {"password": "123", "role": "admin"},
    "manager": {"password": "123", "role": "manager"},
}

DB_CONFIG = {
    "host": "localhost",
    "port": 5433,
    "dbname": "autoservice",
    "user": "postgres",
    "password": "password",
}


def get_conn():
    return psycopg2.connect(**DB_CONFIG)


def current_user():
    return session.get("user")


def role_required(*allowed_roles):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            user = current_user()
            if not user:
                return load_dashboard_data(error="Спочатку увійдіть у систему (логін: admin або manager, пароль: 123).")
            if user.get("role") not in allowed_roles:
                return load_dashboard_data(error=f"Недостатньо прав для ролі '{user.get('role')}'.")
            return fn(*args, **kwargs)
        return wrapper
    return decorator


def load_dashboard_data(error=None, message=None, q="", status="", sort="id_desc"):
    q = (q or "").strip()
    status = (status or "").strip()
    sort = sort or "id_desc"

    order_by_map = {
        "id_desc": "wo.order_id DESC",
        "amount_desc": "wo.total_amount DESC, wo.order_id DESC",
        "amount_asc": "wo.total_amount ASC, wo.order_id DESC",
        "client_asc": "c.full_name ASC, wo.order_id DESC",
    }
    order_clause = order_by_map.get(sort, "wo.order_id DESC")

    where_parts = []
    params = []
    if q:
        where_parts.append("""
            (c.full_name ILIKE %s OR v.make ILIKE %s OR v.model ILIKE %s
             OR v.license_plate ILIKE %s OR m.full_name ILIKE %s)
        """)
        like_q = f"%{q}%"
        params.extend([like_q, like_q, like_q, like_q, like_q])
    if status in ("open", "in_progress", "completed"):
        where_parts.append("wo.status = %s")
        params.append(status)

    where_sql = ("WHERE " + " AND ".join(where_parts)) if where_parts else ""

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT wo.order_id, c.full_name, v.make || ' ' || v.model, v.license_plate,
                       m.full_name, wo.status, wo.total_amount
                FROM work_orders wo
                JOIN vehicles v ON wo.vehicle_id = v.vehicle_id
                JOIN clients c ON v.client_id = c.client_id
                JOIN mechanics m ON wo.mechanic_id = m.mechanic_id
                {where_sql}
                ORDER BY {order_clause}
                LIMIT 20;
                """,
                params,
            )
            orders = cur.fetchall()

            cur.execute("SELECT vehicle_id, license_plate, make, model FROM vehicles ORDER BY vehicle_id;")
            vehicles = cur.fetchall()

            cur.execute("SELECT mechanic_id, full_name FROM mechanics WHERE is_active = TRUE ORDER BY mechanic_id;")
            mechanics = cur.fetchall()

            cur.execute("""
                SELECT m.full_name,
                       COALESCE(SUM(wo.total_amount), 0) AS revenue,
                       ROUND(
                           COALESCE(SUM(wo.total_amount), 0) * 100.0 /
                           NULLIF(SUM(COALESCE(SUM(wo.total_amount), 0)) OVER (), 0),
                           2
                       ) AS share_pct
                FROM mechanics m
                LEFT JOIN work_orders wo ON m.mechanic_id = wo.mechanic_id
                GROUP BY m.mechanic_id, m.full_name
                ORDER BY revenue DESC;
            """)
            stats = cur.fetchall()

    return render_template(
        "index.html",
        orders=orders,
        vehicles=vehicles,
        mechanics=mechanics,
        stats=stats,
        user=current_user(),
        error=error,
        message=message,
        q=q,
        status=status,
        sort=sort,
    )


@app.route("/login", methods=["POST"])
def login():
    username = (request.form.get("username") or "").strip()
    password = (request.form.get("password") or "").strip()
    account = USERS.get(username)
    if not account or account["password"] != password:
        return load_dashboard_data(error="Невірний логін або пароль.")
    session["user"] = {"username": username, "role": account["role"]}
    return redirect(url_for("index", msg=f"Вхід виконано як {username} ({account['role']})."))


@app.route("/logout")
def logout():
    session.pop("user", None)
    return redirect(url_for("index", msg="Ви вийшли із системи."))


@app.route("/export/excel")
def export_excel():
    wb = Workbook()
    ws = wb.active
    ws.title = "WorkOrders"
    ws.append(["ID", "Клієнт", "Автомобіль", "Номерний знак", "Механік", "Статус", "Сума, грн"])

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT wo.order_id, c.full_name, v.make || ' ' || v.model,
                       v.license_plate, m.full_name, wo.status, wo.total_amount
                FROM work_orders wo
                JOIN vehicles v ON wo.vehicle_id = v.vehicle_id
                JOIN clients c ON v.client_id = c.client_id
                JOIN mechanics m ON wo.mechanic_id = m.mechanic_id
                ORDER BY wo.order_id DESC;
            """)
            for row in cur.fetchall():
                ws.append([
                    row[0],
                    row[1],
                    row[2],
                    row[3],
                    row[4],
                    row[5],
                    float(row[6]) if row[6] is not None else 0.0,
                ])

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return send_file(
        buf,
        as_attachment=True,
        download_name="autoservice_work_orders.xlsx",
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


@app.route("/api/health")
def api_health():
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1;")
                cur.fetchone()
        return jsonify({"status": "ok", "database": "autoservice", "port": 5433})
    except Exception as e:
        return jsonify({"status": "error", "details": str(e)}), 500


@app.route("/api/orders")
def api_orders():
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT wo.order_id, wo.status, wo.total_amount,
                       c.full_name AS client_name,
                       v.make, v.model, v.license_plate,
                       m.full_name AS mechanic_name
                FROM work_orders wo
                JOIN vehicles v ON wo.vehicle_id = v.vehicle_id
                JOIN clients c ON v.client_id = c.client_id
                JOIN mechanics m ON wo.mechanic_id = m.mechanic_id
                ORDER BY wo.order_id DESC;
            """)
            rows = cur.fetchall()
    data = [
        {
            "order_id": r[0],
            "status": r[1],
            "total_amount": float(r[2]) if r[2] is not None else 0.0,
            "client_name": r[3],
            "vehicle": f"{r[4]} {r[5]}",
            "license_plate": r[6],
            "mechanic_name": r[7],
        }
        for r in rows
    ]
    return jsonify({"count": len(data), "orders": data})


@app.route("/")
def index():
    return load_dashboard_data(
        error=request.args.get("err"),
        message=request.args.get("msg"),
        q=request.args.get("q", ""),
        status=request.args.get("status", ""),
        sort=request.args.get("sort", "id_desc"),
    )


@app.route("/clients/add", methods=["POST"])
@role_required("admin", "manager")
def add_client():
    full_name = (request.form.get("full_name") or "").strip()
    phone = (request.form.get("phone") or "").strip()
    email = (request.form.get("email") or "").strip() or None

    if len(full_name) < 3:
        return load_dashboard_data(error="ПІБ клієнта має містити щонайменше 3 символи.")
    if not re.fullmatch(r"\+?[0-9\s\-()]{7,20}", phone):
        return load_dashboard_data(error="Некоректний формат номера телефону.")

    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO clients (full_name, phone, email) VALUES (%s, %s, %s);",
                    (full_name, phone, email),
                )
        return redirect(url_for("index", msg="Клієнта успішно додано."))
    except Exception as e:
        return load_dashboard_data(error=f"Помилка збереження клієнта: {e}")


@app.route("/orders/add", methods=["POST"])
@role_required("admin", "manager")
def add_order():
    try:
        vehicle_id = int(request.form.get("vehicle_id", "0"))
        mechanic_id = int(request.form.get("mechanic_id", "0"))
        total_amount = float(request.form.get("total_amount", "0"))
    except ValueError:
        return load_dashboard_data(error="Некоректні числові значення у формі замовлення.")

    notes = (request.form.get("notes") or "").strip() or None

    if vehicle_id <= 0 or mechanic_id <= 0:
        return load_dashboard_data(error="Оберіть коректний автомобіль та механіка.")
    if total_amount < 0:
        return load_dashboard_data(error="Сума замовлення не може бути від'ємною.")

    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO work_orders (vehicle_id, mechanic_id, status, total_amount, notes)
                    VALUES (%s, %s, 'open', %s, %s);
                    """,
                    (vehicle_id, mechanic_id, total_amount, notes),
                )
        return redirect(url_for("index", msg="Замовлення-наряд успішно створено."))
    except Exception as e:
        return load_dashboard_data(error=f"Помилка створення замовлення: {e}")


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
