# Звіт з лабораторної роботи №4

## Загальна інформація
- ПІБ студента: Бугайчук Дмитро
- Група: ІПЗ-32
- Варіант (предметна область): Система обліку автосервісу (`autoservice`)
- Рівень виконання: Рівень 3

## Опис предметної області
Предметною областю проєкту обрано **«Систему обліку автосервісу»** (`autoservice`). Система охоплює облік клієнтів та їхніх автомобілів, майстрів (механіків), довідник послуг і запчастин на складі, а також оформлення й супроводження замовлень-нарядів на ремонт та технічне обслуговування.

## Концептуальна модель
Концептуальна модель включає 8 взаємопов'язаних сутностей (основних таблиць та таблиць зв'язку «багато до багатьох»):

- **Клієнти (`clients`)**: ідентифікатор (`client_id`), ПІБ (`full_name`), номер телефону (`phone`), електронна пошта (`email`), дата створення запису (`created_at`).
- **Автомобілі (`vehicles`)**: ідентифікатор (`vehicle_id`), власник (`client_id`), державний номер (`license_plate`), VIN-код (`vin`), марка (`make`), модель (`model`), рік випуску (`production_year`), пробіг у кілометрах (`mileage_km`).
- **Механіки (`mechanics`)**: ідентифікатор (`mechanic_id`), ПІБ (`full_name`), спеціалізація (`specialization`), погодинна ставка (`hourly_rate`), ознака активності (`is_active`), дата працевлаштування (`hired_at`).
- **Послуги (`services`)**: ідентифікатор (`service_id`), назва послуги (`name`), категорія (`category`), базова вартість (`base_price`), орієнтовна тривалість у годинах (`estimated_hours`).
- **Запчастини (`parts`)**: ідентифікатор (`part_id`), артикул (`sku`), назва (`name`), кількість на складі (`stock_quantity`), мінімальний залишок (`min_stock_level`), ціна за одиницю (`unit_price`).
- **Замовлення-наряди (`work_orders`)**: ідентифікатор (`order_id`), автомобіль (`vehicle_id`), механік (`mechanic_id`), статус (`status`: `open`, `in_progress`, `completed`, `cancelled`), дати відкриття (`opened_at`) та закриття (`closed_at`), загальна сума (`total_amount`), примітки (`notes`).
- **Послуги в замовленні (`order_services`)**: зв'язок замовлення-наряду (`order_id`) та послуги (`service_id`) з кількістю (`quantity`) та ціною за одиницю (`unit_price`).
- **Запчастини в замовленні (`order_parts`)**: зв'язок замовлення-наряду (`order_id`) та запчастини (`part_id`) з кількістю (`quantity`) та ціною за одиницю (`unit_price`).

Зв'язки між сутностями:
- один клієнт може володіти кількома автомобілями (`clients` $1 \to N$ `vehicles`);
- один автомобіль може мати кілька замовлень-нарядів (`vehicles` $1 \to N$ `work_orders`);
- одному механіку може бути призначено кілька замовлень-нарядів (`mechanics` $1 \to N$ `work_orders`);
- замовлення-наряд може включати кілька послуг, а послуга може використовуватися в кількох замовленнях (`work_orders` $M \leftrightarrow N$ `services` через `order_services`);
- замовлення-наряд може списувати кілька запчастин, а запчастина може використовуватися в кількох замовленнях (`work_orders` $M \leftrightarrow N$ `parts` через `order_parts`).

```mermaid
erDiagram
    clients ||--o{ vehicles : "owns"
    vehicles ||--o{ work_orders : "has"
    mechanics ||--o{ work_orders : "assigned_to"
    work_orders ||--o{ order_services : "includes"
    services ||--o{ order_services : "used_in"
    work_orders ||--o{ order_parts : "consumes"
    parts ||--o{ order_parts : "used_in"

    clients {
        int client_id PK
        varchar full_name
        varchar phone
        varchar email
        timestamp created_at
    }
    vehicles {
        int vehicle_id PK
        int client_id FK
        varchar license_plate
        varchar vin
        varchar make
        varchar model
        int production_year
        int mileage_km
    }
    mechanics {
        int mechanic_id PK
        varchar full_name
        varchar specialization
        numeric hourly_rate
        boolean is_active
        date hired_at
    }
    services {
        int service_id PK
        varchar name
        varchar category
        numeric base_price
        numeric estimated_hours
    }
    parts {
        int part_id PK
        varchar sku
        varchar name
        int stock_quantity
        int min_stock_level
        numeric unit_price
    }
    work_orders {
        int order_id PK
        int vehicle_id FK
        int mechanic_id FK
        varchar status
        timestamp opened_at
        timestamp closed_at
        numeric total_amount
        text notes
    }
    order_services {
        int order_id PK,FK
        int service_id PK,FK
        int quantity
        numeric unit_price
    }
    order_parts {
        int order_id PK,FK
        int part_id PK,FK
        int quantity
        numeric unit_price
    }
```



## Логічна схема
Логічну схему спроєктовано у **третій нормальній формі (3НФ)**: кожна таблиця має первинний ключ (`PRIMARY KEY`), зв'язки реалізовано через зовнішні ключі (`FOREIGN KEY`), відношення «багато до багатьох» між замовленнями-нарядами, послугами та запчастинами винесено в окремі таблиці `order_services` і `order_parts`, а атрибути залежать лише від первинного ключа без дублювання та транзитивних залежностей.

Основні зв'язки та обмеження цілісності:
- `vehicles.client_id` посилається на `clients.client_id` (`ON DELETE RESTRICT`);
- `work_orders.vehicle_id` посилається на `vehicles.vehicle_id` (`ON DELETE RESTRICT`) та `work_orders.mechanic_id` посилається на `mechanics.mechanic_id` (`ON DELETE RESTRICT`);
- `order_services` має складений первинний ключ `(order_id, service_id)` та зовнішні ключі на `work_orders` (`ON DELETE CASCADE`) і `services` (`ON DELETE RESTRICT`);
- `order_parts` має складений первинний ключ `(order_id, part_id)` та зовнішні ключі на `work_orders` (`ON DELETE CASCADE`) і `parts` (`ON DELETE RESTRICT`);
- додатково застосовано обмеження `UNIQUE`, `NOT NULL` та `CHECK` (перевірка року випуску авто, пробігу, погодинної ставки, статусу замовлення, дат відкриття/закриття та залишків на складі).

## Реалізація в PostgreSQL
Основні SQL-скрипти створення таблиць, представлень (`VIEW`), збережених процедур та тригерів у базі даних `autoservice`:

```sql
CREATE TABLE clients (
    client_id SERIAL PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    phone VARCHAR(25) UNIQUE NOT NULL,
    email VARCHAR(120) UNIQUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE vehicles (
    vehicle_id SERIAL PRIMARY KEY,
    client_id INT NOT NULL,
    license_plate VARCHAR(20) UNIQUE NOT NULL,
    vin VARCHAR(17) UNIQUE NOT NULL,
    make VARCHAR(60) NOT NULL,
    model VARCHAR(60) NOT NULL,
    production_year INT NOT NULL CHECK (production_year >= 1950 AND production_year <= EXTRACT(YEAR FROM CURRENT_DATE)::INT + 1),
    mileage_km INT NOT NULL DEFAULT 0 CHECK (mileage_km >= 0),
    FOREIGN KEY (client_id) REFERENCES clients(client_id) ON DELETE RESTRICT
);

CREATE TABLE mechanics (
    mechanic_id SERIAL PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    specialization VARCHAR(80) NOT NULL,
    hourly_rate NUMERIC(10, 2) NOT NULL CHECK (hourly_rate > 0),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    hired_at DATE NOT NULL DEFAULT CURRENT_DATE
);

CREATE TABLE services (
    service_id SERIAL PRIMARY KEY,
    name VARCHAR(120) UNIQUE NOT NULL,
    category VARCHAR(60) NOT NULL,
    base_price NUMERIC(10, 2) NOT NULL CHECK (base_price >= 0),
    estimated_hours NUMERIC(4, 1) NOT NULL DEFAULT 1.0 CHECK (estimated_hours > 0)
);

CREATE TABLE parts (
    part_id SERIAL PRIMARY KEY,
    sku VARCHAR(40) UNIQUE NOT NULL,
    name VARCHAR(140) NOT NULL,
    stock_quantity INT NOT NULL DEFAULT 0 CHECK (stock_quantity >= 0),
    min_stock_level INT NOT NULL DEFAULT 3 CHECK (min_stock_level >= 0),
    unit_price NUMERIC(10, 2) NOT NULL CHECK (unit_price >= 0)
);

CREATE TABLE work_orders (
    order_id SERIAL PRIMARY KEY,
    vehicle_id INT NOT NULL,
    mechanic_id INT NOT NULL,
    status VARCHAR(25) NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'in_progress', 'completed', 'cancelled')),
    opened_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    closed_at TIMESTAMP,
    total_amount NUMERIC(10, 2) NOT NULL DEFAULT 0.00 CHECK (total_amount >= 0),
    notes TEXT,
    FOREIGN KEY (vehicle_id) REFERENCES vehicles(vehicle_id) ON DELETE RESTRICT,
    FOREIGN KEY (mechanic_id) REFERENCES mechanics(mechanic_id) ON DELETE RESTRICT,
    CHECK (closed_at IS NULL OR closed_at >= opened_at)
);

CREATE TABLE order_services (
    order_id INT NOT NULL,
    service_id INT NOT NULL,
    quantity INT NOT NULL DEFAULT 1 CHECK (quantity > 0),
    unit_price NUMERIC(10, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, service_id),
    FOREIGN KEY (order_id) REFERENCES work_orders(order_id) ON DELETE CASCADE,
    FOREIGN KEY (service_id) REFERENCES services(service_id) ON DELETE RESTRICT
);

CREATE TABLE order_parts (
    order_id INT NOT NULL,
    part_id INT NOT NULL,
    quantity INT NOT NULL DEFAULT 1 CHECK (quantity > 0),
    unit_price NUMERIC(10, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, part_id),
    FOREIGN KEY (order_id) REFERENCES work_orders(order_id) ON DELETE CASCADE,
    FOREIGN KEY (part_id) REFERENCES parts(part_id) ON DELETE RESTRICT
);
```

Представлення, процедури та тригери рівня 2:
```sql
CREATE OR REPLACE VIEW v_open_work_orders AS
SELECT
    wo.order_id,
    wo.status,
    wo.opened_at,
    c.full_name AS client_name,
    v.make,
    v.model,
    v.license_plate,
    m.full_name AS mechanic_name,
    wo.total_amount
FROM work_orders wo
JOIN vehicles v ON wo.vehicle_id = v.vehicle_id
JOIN clients c ON v.client_id = c.client_id
JOIN mechanics m ON wo.mechanic_id = m.mechanic_id
WHERE wo.status IN ('open', 'in_progress');

CREATE OR REPLACE VIEW v_parts_stock_status AS
SELECT
    part_id,
    sku,
    name,
    stock_quantity,
    min_stock_level,
    unit_price,
    (stock_quantity <= min_stock_level) AS is_low_stock
FROM parts
ORDER BY stock_quantity ASC;

CREATE OR REPLACE PROCEDURE sp_add_service_to_order(
    p_order_id INT,
    p_service_id INT,
    p_quantity INT DEFAULT 1
)
LANGUAGE plpgsql
AS $$
DECLARE
    v_price NUMERIC(10, 2);
BEGIN
    SELECT base_price INTO v_price FROM services WHERE service_id = p_service_id;
    IF v_price IS NULL THEN
        RAISE EXCEPTION 'Service % not found', p_service_id;
    END IF;

    INSERT INTO order_services (order_id, service_id, quantity, unit_price)
    VALUES (p_order_id, p_service_id, p_quantity, v_price)
    ON CONFLICT (order_id, service_id)
    DO UPDATE SET
        quantity = order_services.quantity + EXCLUDED.quantity,
        unit_price = EXCLUDED.unit_price;

    UPDATE work_orders
    SET total_amount = (
        SELECT COALESCE(SUM(quantity * unit_price), 0) FROM order_services WHERE order_id = p_order_id
    ) + (
        SELECT COALESCE(SUM(quantity * unit_price), 0) FROM order_parts WHERE order_id = p_order_id
    )
    WHERE order_id = p_order_id;
END;
$$;

CREATE OR REPLACE PROCEDURE sp_add_part_to_order(
    p_order_id INT,
    p_part_id INT,
    p_quantity INT DEFAULT 1
)
LANGUAGE plpgsql
AS $$
DECLARE
    v_price NUMERIC(10, 2);
    v_stock INT;
BEGIN
    SELECT unit_price, stock_quantity INTO v_price, v_stock
    FROM parts WHERE part_id = p_part_id;

    IF v_price IS NULL THEN
        RAISE EXCEPTION 'Part % not found', p_part_id;
    END IF;

    IF v_stock < p_quantity THEN
        RAISE EXCEPTION 'Not enough stock for part %: available %, requested %', p_part_id, v_stock, p_quantity;
    END IF;

    UPDATE parts
    SET stock_quantity = stock_quantity - p_quantity
    WHERE part_id = p_part_id;

    INSERT INTO order_parts (order_id, part_id, quantity, unit_price)
    VALUES (p_order_id, p_part_id, p_quantity, v_price)
    ON CONFLICT (order_id, part_id)
    DO UPDATE SET
        quantity = order_parts.quantity + EXCLUDED.quantity,
        unit_price = EXCLUDED.unit_price;

    UPDATE work_orders
    SET total_amount = (
        SELECT COALESCE(SUM(quantity * unit_price), 0) FROM order_services WHERE order_id = p_order_id
    ) + (
        SELECT COALESCE(SUM(quantity * unit_price), 0) FROM order_parts WHERE order_id = p_order_id
    )
    WHERE order_id = p_order_id;
END;
$$;

CREATE OR REPLACE PROCEDURE sp_close_work_order(p_order_id INT)
LANGUAGE plpgsql
AS $$
BEGIN
    UPDATE work_orders
    SET status = 'completed',
        closed_at = COALESCE(closed_at, NOW()),
        total_amount = (
            SELECT COALESCE(SUM(quantity * unit_price), 0) FROM order_services WHERE order_id = p_order_id
        ) + (
            SELECT COALESCE(SUM(quantity * unit_price), 0) FROM order_parts WHERE order_id = p_order_id
        )
    WHERE order_id = p_order_id;
END;
$$;

CREATE OR REPLACE FUNCTION fn_recalc_order_total()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    v_order_id INT;
BEGIN
    v_order_id := COALESCE(NEW.order_id, OLD.order_id);

    UPDATE work_orders
    SET total_amount = (
        SELECT COALESCE(SUM(quantity * unit_price), 0)
        FROM order_services
        WHERE order_id = v_order_id
    ) + (
        SELECT COALESCE(SUM(quantity * unit_price), 0)
        FROM order_parts
        WHERE order_id = v_order_id
    )
    WHERE order_id = v_order_id;

    RETURN NULL;
END;
$$;

DROP TRIGGER IF EXISTS trg_recalc_order_total_services ON order_services;
CREATE TRIGGER trg_recalc_order_total_services
AFTER INSERT OR UPDATE OR DELETE ON order_services
FOR EACH ROW
EXECUTE FUNCTION fn_recalc_order_total();

DROP TRIGGER IF EXISTS trg_recalc_order_total_parts ON order_parts;
CREATE TRIGGER trg_recalc_order_total_parts
AFTER INSERT OR UPDATE OR DELETE ON order_parts
FOR EACH ROW
EXECUTE FUNCTION fn_recalc_order_total();

CREATE OR REPLACE FUNCTION fn_check_part_stock()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    v_stock INT;
BEGIN
    SELECT stock_quantity INTO v_stock
    FROM parts
    WHERE part_id = NEW.part_id;

    IF v_stock IS NULL THEN
        RAISE EXCEPTION 'Part % does not exist', NEW.part_id;
    END IF;

    IF v_stock < NEW.quantity THEN
        RAISE EXCEPTION 'Insufficient stock for part %: available %, required %', NEW.part_id, v_stock, NEW.quantity;
    END IF;

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_check_part_stock ON order_parts;
CREATE TRIGGER trg_check_part_stock
BEFORE INSERT OR UPDATE ON order_parts
FOR EACH ROW
EXECUTE FUNCTION fn_check_part_stock();
```

![Створення представлень та вибірка даних із v_open_work_orders і v_parts_stock_status](screenshots/image8.png)
![Створення збережених процедур та перевірка оновлення суми замовлення](screenshots/image9.png)
![Список створених тригерів для таблиць order_parts та order_services](screenshots/image10.png)

## Налаштування Docker
Базу даних розгорнуто у Docker-контейнері `autoservice_db` (образ `postgres:17-alpine`, база даних `autoservice`, прокидання зовнішнього порту `5433` на внутрішній порт `5432`) за допомогою `docker-compose.yml`. Запуск контейнера та перевірка таблиць виконуються командами Docker Compose та `psql`.

![Запуск контейнера Docker та перевірка таблиць у базі даних](screenshots/image1.png)

## SQL-запити
У базі даних `autoservice` виконано запити різної складності для вибірки, об'єднання, агрегації та аналітики:

1. **Фільтрація та сортування замовлень-нарядів (`WHERE` + `ORDER BY`)** — вибирає активні замовлення зі статусами `open` та `in_progress` у порядку спадання суми:
```sql
SELECT order_id, status, total_amount
FROM work_orders
WHERE status IN ('open', 'in_progress')
ORDER BY total_amount DESC;
```
![Фільтрація та сортування активних замовлень-нарядів](screenshots/image2.png)

2. **Об'єднання таблиць автомобілів і клієнтів (`JOIN`)** — виводить список автомобілів разом із даними власників, відсортований за ПІБ клієнта:
```sql
SELECT c.full_name, c.phone, v.make, v.model, v.license_plate
FROM vehicles v
JOIN clients c ON v.client_id = c.client_id
ORDER BY c.full_name;
```
![Список автомобілів та їхніх власників через JOIN](screenshots/image3.png)

3. **Агрегація та групування по механіках (`COUNT`, `SUM`, `LEFT JOIN`, `GROUP BY`)** — підраховує кількість замовлень і загальну суму по кожному механіку (включно з тими, хто не має замовлень, через `LEFT JOIN` і `COALESCE`):
```sql
SELECT m.full_name, COUNT(wo.order_id) AS orders_count, COALESCE(SUM(wo.total_amount), 0) AS total_sum
FROM mechanics m
LEFT JOIN work_orders wo ON m.mechanic_id = wo.mechanic_id
GROUP BY m.mechanic_id, m.full_name
ORDER BY total_sum DESC;
```
![Статистика замовлень і сум по кожному механіку](screenshots/image4.png)

4. **Підзапит для пошуку дорогих запчастин (`WHERE ... > (SELECT AVG(...))`)** — відбирає позиції зі складу, ціна яких вища за середню ціну запчастин:
```sql
SELECT sku, name, unit_price
FROM parts
WHERE unit_price > (SELECT AVG(unit_price) FROM parts)
ORDER BY unit_price DESC;
```
![Запчастини з ціною вищою за середню за допомогою підзапиту](screenshots/image5.png)

5. **Багатотабличний `JOIN` для детального перегляду замовлень-нарядів** — об'єднує `work_orders`, `vehicles`, `clients` та `mechanics`:
```sql
SELECT wo.order_id, c.full_name AS client_name, v.license_plate, m.full_name AS mechanic_name, wo.total_amount
FROM work_orders wo
JOIN vehicles v ON wo.vehicle_id = v.vehicle_id
JOIN clients c ON v.client_id = c.client_id
JOIN mechanics m ON wo.mechanic_id = m.mechanic_id
ORDER BY wo.order_id;
```
![Детальний список замовлень-нарядів із кількома JOIN](screenshots/image6.png)

6. **Аналітичні запити з агрегацією та віконними функціями** — оцінюють виручку за категоріями послуг, частку виручки кожного механіка (`SUM(...) OVER ()`) та обсяги використання запчастин:
```sql
-- 1. Аналітика по категоріях послуг
SELECT s.category,
       COUNT(os.service_id) AS items_count,
       SUM(os.quantity) AS total_qty,
       SUM(os.quantity * os.unit_price) AS category_revenue
FROM services s
LEFT JOIN order_services os ON s.service_id = os.service_id
GROUP BY s.category
ORDER BY category_revenue DESC NULLS LAST;

-- 2. Навантаження механіків та частка виручки (%)
SELECT m.full_name,
       COUNT(wo.order_id) AS orders_count,
       COALESCE(SUM(wo.total_amount), 0) AS revenue,
       ROUND(
           COALESCE(SUM(wo.total_amount), 0) * 100.0 /
           NULLIF(SUM(COALESCE(SUM(wo.total_amount), 0)) OVER (), 0),
           2
       ) AS revenue_share_pct
FROM mechanics m
LEFT JOIN work_orders wo ON m.mechanic_id = wo.mechanic_id
GROUP BY m.mechanic_id, m.full_name
ORDER BY revenue DESC;

-- 3. Топ запчастин за сумою використання в замовленнях
SELECT p.sku,
       p.name,
       COALESCE(SUM(op.quantity), 0) AS used_qty,
       COALESCE(SUM(op.quantity * op.unit_price), 0) AS parts_revenue
FROM parts p
LEFT JOIN order_parts op ON p.part_id = op.part_id
GROUP BY p.part_id, p.sku, p.name
HAVING COALESCE(SUM(op.quantity), 0) > 0
ORDER BY parts_revenue DESC;
```
![Аналітичний запит навантаження механіків та частки виручки у відсотках](screenshots/image11.png)

## Консольний застосунок
Реалізовано консольний застосунок на Python (`psycopg2`) для підключення до `localhost:5433` (`autoservice`) та виконання базових CRUD-операцій (`READ`, `CREATE`, `UPDATE`, `DELETE`) над таблицями бази даних:

```python
import psycopg2

DB_CONFIG = {
    "host": "localhost",
    "port": 5433,
    "dbname": "autoservice",
    "user": "postgres",
    "password": "password",
}


def get_connection():
    return psycopg2.connect(**DB_CONFIG)


def list_clients():
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT client_id, full_name, phone, email FROM clients ORDER BY client_id;")
            rows = cur.fetchall()
            print("\n--- Клієнти ---")
            for r in rows:
                print(f"ID: {r[0]} | {r[1]} | тел: {r[2]} | email: {r[3]}")


def add_client():
    full_name = input("ПІБ клієнта: ").strip()
    phone = input("Телефон (напр. +380509998877): ").strip()
    email = input("Email (можна залишити порожнім): ").strip() or None

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO clients (full_name, phone, email) VALUES (%s, %s, %s) RETURNING client_id;",
                (full_name, phone, email),
            )
            new_id = cur.fetchone()[0]
            print(f"Додано клієнта з ID: {new_id}")


def update_client_phone():
    client_id = input("Введіть ID клієнта для оновлення: ").strip()
    new_phone = input("Новий телефон: ").strip()

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE clients SET phone = %s WHERE client_id = %s RETURNING client_id, full_name, phone;",
                (new_phone, client_id),
            )
            updated = cur.fetchone()
            if updated:
                print(f"Оновлено: ID={updated[0]}, {updated[1]}, новий тел: {updated[2]}")
            else:
                print("Клієнта з таким ID не знайдено.")


def delete_client():
    client_id = input("Введіть ID клієнта для видалення: ").strip()

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM clients WHERE client_id = %s RETURNING client_id, full_name;", (client_id,))
            deleted = cur.fetchone()
            if deleted:
                print(f"Видалено клієнта: ID={deleted[0]}, {deleted[1]}")
            else:
                print("Клієнта з таким ID не знайдено або є пов'язані авто.")


def main():
    while True:
        print("\n=== Автосервіс — CRUD меню ===")
        print("1. Показати всіх клієнтів")
        print("2. Додати клієнта")
        print("3. Оновити телефон клієнта")
        print("4. Видалити клієнта")
        print("0. Вихід")
        choice = input("Оберіть дію: ").strip()

        try:
            if choice == "1":
                list_clients()
            elif choice == "2":
                add_client()
            elif choice == "3":
                update_client_phone()
            elif choice == "4":
                delete_client()
            elif choice == "0":
                print("Вихід із програми.")
                break
            else:
                print("Невірний вибір.")
        except Exception as e:
            print(f"Помилка: {e}")


if __name__ == "__main__":
    main()
```

![Робота консольного застосунку CRUD на Python з базою PostgreSQL](screenshots/image7.png)

## Вебзастосунок
Реалізовано вебзастосунок на **Flask** (`web_app/app.py`) з HTML-шаблонами (`web_app/templates/index.html`) для перегляду замовлень-нарядів, додавання клієнтів і створення нових замовлень-нарядів із серверною валідацією введених даних та контролем збереження записів у базі даних PostgreSQL:

```python
import re
from flask import Flask, render_template, request, redirect, url_for
import psycopg2

app = Flask(__name__)
app.secret_key = "dev-secret-key"

DB_CONFIG = {
    "host": "localhost",
    "port": 5433,
    "dbname": "autoservice",
    "user": "postgres",
    "password": "password",
}


def get_conn():
    return psycopg2.connect(**DB_CONFIG)


def load_dashboard_data(error=None, message=None):
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT wo.order_id, c.full_name, v.make || ' ' || v.model, v.license_plate,
                       m.full_name, wo.status, wo.total_amount
                FROM work_orders wo
                JOIN vehicles v ON wo.vehicle_id = v.vehicle_id
                JOIN clients c ON v.client_id = c.client_id
                JOIN mechanics m ON wo.mechanic_id = m.mechanic_id
                ORDER BY wo.order_id DESC
                LIMIT 15;
            """)
            orders = cur.fetchall()

            cur.execute("SELECT vehicle_id, license_plate, make, model FROM vehicles ORDER BY vehicle_id;")
            vehicles = cur.fetchall()

            cur.execute("SELECT mechanic_id, full_name FROM mechanics WHERE is_active = TRUE ORDER BY mechanic_id;")
            mechanics = cur.fetchall()

    return render_template(
        "index.html",
        orders=orders,
        vehicles=vehicles,
        mechanics=mechanics,
        error=error,
        message=message,
    )


@app.route("/")
def index():
    msg = request.args.get("msg")
    err = request.args.get("err")
    return load_dashboard_data(error=err, message=msg)


@app.route("/clients/add", methods=["POST"])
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
```

![Головна сторінка вебзастосунку Автосервіс на Flask](screenshots/image12.png)
![Успішне додавання клієнта через вебформу на Flask](screenshots/image13.png)
![Перевірка збереження нового клієнта в таблиці clients бази autoservice](screenshots/image14.png)

## Розширена функціональність (рівень 3)
У межах Рівня 3 реалізовано додаткові можливості інформаційної системи:

1. **Індекси продуктивності та логування операцій (`data_operation_logs`)**: створено індекси за ключовими полями та статусами, таблицю журналу `data_operation_logs` і тригерну функцію `fn_log_data_operation()` для фіксації операцій `INSERT`, `UPDATE`, `DELETE` з даними у форматі `JSONB`:
```sql
CREATE INDEX IF NOT EXISTS idx_vehicles_client_id ON vehicles(client_id);
CREATE INDEX IF NOT EXISTS idx_work_orders_status_opened ON work_orders(status, opened_at DESC);
CREATE INDEX IF NOT EXISTS idx_work_orders_mechanic_id ON work_orders(mechanic_id);
CREATE INDEX IF NOT EXISTS idx_order_parts_part_id ON order_parts(part_id);
CREATE INDEX IF NOT EXISTS idx_order_services_service_id ON order_services(service_id);

CREATE TABLE IF NOT EXISTS data_operation_logs (
    log_id SERIAL PRIMARY KEY,
    table_name VARCHAR(60) NOT NULL,
    operation VARCHAR(10) NOT NULL,
    record_id TEXT,
    details JSONB,
    changed_by VARCHAR(100) DEFAULT CURRENT_USER,
    changed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE OR REPLACE FUNCTION fn_log_data_operation()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    v_rec_id TEXT;
    v_row JSONB;
BEGIN
    v_row := CASE WHEN TG_OP = 'DELETE' THEN to_jsonb(OLD) ELSE to_jsonb(NEW) END;
    v_rec_id := COALESCE(v_row ->> 'order_id', v_row ->> 'client_id');

    IF TG_OP = 'INSERT' THEN
        INSERT INTO data_operation_logs (table_name, operation, record_id, details)
        VALUES (TG_TABLE_NAME, TG_OP, v_rec_id, to_jsonb(NEW));
        RETURN NEW;
    ELSIF TG_OP = 'UPDATE' THEN
        INSERT INTO data_operation_logs (table_name, operation, record_id, details)
        VALUES (
            TG_TABLE_NAME,
            TG_OP,
            v_rec_id,
            jsonb_build_object('old', to_jsonb(OLD), 'new', to_jsonb(NEW))
        );
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        INSERT INTO data_operation_logs (table_name, operation, record_id, details)
        VALUES (TG_TABLE_NAME, TG_OP, v_rec_id, to_jsonb(OLD));
        RETURN OLD;
    END IF;
    RETURN NULL;
END;
$$;

DROP TRIGGER IF EXISTS trg_log_work_orders ON work_orders;
CREATE TRIGGER trg_log_work_orders
AFTER INSERT OR UPDATE OR DELETE ON work_orders
FOR EACH ROW
EXECUTE FUNCTION fn_log_data_operation();

DROP TRIGGER IF EXISTS trg_log_clients ON clients;
CREATE TRIGGER trg_log_clients
AFTER INSERT OR UPDATE OR DELETE ON clients
FOR EACH ROW
EXECUTE FUNCTION fn_log_data_operation();

UPDATE work_orders SET notes = 'Перевірено індекси та логування' WHERE order_id = 9;

SELECT log_id, table_name, operation, record_id, changed_at
FROM data_operation_logs
ORDER BY log_id DESC
LIMIT 5;
```
![Створення індексів та перевірка запису в журналі data_operation_logs](screenshots/image15.png)
![](screenshots/image16.png)

2. **Резервне копіювання БД (`pg_dump`) та JSON API endpoints (`/api/health`, `/api/orders`)**:
```powershell
docker exec autoservice_db pg_dump -U postgres -d autoservice > backups\autoservice_<timestamp>.sql
```
```python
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
```
![Перевірка JSON API endpoint /api/health у браузері](screenshots/image17.png)

3. **Аутентифікація з ролями (`admin`, `manager`) та клієнтська JS-валідація**:
```javascript
    document.getElementById("client-form").addEventListener("submit", function(e) {
      const name = document.getElementById("client_name").value.trim();
      const phone = document.getElementById("client_phone").value.trim();
      if (name.length < 3) {
        e.preventDefault();
        showJsError("ПІБ клієнта має містити щонайменше 3 символи.");
        return;
      }
      if (!/^\+?[0-9\s\-()]{7,20}$/.test(phone)) {
        e.preventDefault();
        showJsError("Введіть коректний номер телефону (від 7 символів).");
      }
    });

    document.getElementById("order-form").addEventListener("submit", function(e) {
      const amount = parseFloat(document.getElementById("order_amount").value);
      if (isNaN(amount) || amount < 0) {
        e.preventDefault();
        showJsError("Сума замовлення не може бути від'ємною.");
      }
    });
```
![Авторизація користувача admin та спрацювання JS-валідації форми](screenshots/image18.png)

4. **Пошук, фільтрація, сортування, графічна візуалізація статистики та експорт у Excel (`.xlsx`)**:
```python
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
```
![Вебпанель зі статистикою виручки, пошуком, фільтром, сортуванням та експортом у Excel](screenshots/image19.png)

## Висновки
У ході виконання лабораторної роботи №4 спроєктовано та реалізовано систему обліку автосервісу (`autoservice`) у третій нормальній формі (3НФ) на базі PostgreSQL у контейнері Docker (`autoservice_db`, порт `5433`), розроблено консольний CRUD-застосунок та вебзастосунок на Flask, а також реалізовано функціональність Рівня 3.

Здобуто практичні навички проєктування нормалізованих схем БД і ER-діаграм, написання складних SQL-запитів з `JOIN`, агрегацією та віконними функціями, створення представлень, збережених процедур і тригерів на `PL/pgSQL`, роботи з Docker та `psycopg2`, побудови вебпанелі з ролями, валідацією, фільтрацією, візуалізацією, JSON API, резервним копіюванням і вивантаженням даних у формат Excel.

Основні труднощі виникали під час узгодження портів і команд у середовищі термінала при роботі з контейнером PostgreSQL та формуванні звіту з послідовними скріншотами й скриптами, що було вирішено перевіркою підключення, тестуванням кожного етапу та структуризацією документації.

# Контрольні запитання

### 1. Які етапи включає процес розробки бази даних та яке призначення кожного етапу?
Процес проєктування бази даних зазвичай охоплює такі етапи:
* **Аналіз вимог і предметної області:** визначення бізнес-процесів, сутностей, ролей користувачів, потрібних звітів і обмежень системи.
* **Концептуальне проєктування:** побудова високорівневої моделі даних (наприклад, ER-діаграми) із ключовими сутностями та зв'язками без прив'язки до конкретної СУБД.
* **Логічне проєктування:** перетворення концептуальної моделі у структуру таблиць, колонок, первинних і зовнішніх ключів із нормалізацією (зокрема до 3НФ).
* **Фізичне проєктування та реалізація:** вибір конкретної СУБД (наприклад, PostgreSQL), типів даних, індексів, обмежень, тригерів, процедур і розгортання бази (зокрема в Docker).
* **Тестування, наповнення та супровід:** перевірка запитів, цілісності даних, продуктивності, резервного копіювання та подальша еволюція схеми.

### 2. У чому полягає різниця між концептуальною, логічною та фізичною моделями даних?
* **Концептуальна модель** описує *що* зберігає система на рівні бізнес-понять: сутності, їхні основні атрибути та зв'язки між ними, без технічних деталей і типів даних конкретної СУБД.
* **Логічна модель** деталізує структуру в рамках реляційної парадигми: визначає таблиці, точні атрибути, первинні та зовнішні ключі, нормалізацію (1НФ–3НФ), але ще не прив'язана до фізичного зберігання чи специфічних налаштувань сервера.
* **Фізична модель** описує *як* база реалізується у конкретній СУБД: точні типи даних (`SERIAL`, `VARCHAR`, `NUMERIC`, `JSONB`), обмеження (`CHECK`, `UNIQUE`), індекси, тригери, процедури, табличні простори та параметри розгортання.

### 3. Що таке нормалізація бази даних і чому вона важлива? Опишіть вимоги третьої нормальної форми.
**Нормалізація** — це процес упорядкування таблиць і полів реляційної БД за нормальними формами, щоб усунути надлишковість даних та аномалії вставки, оновлення і видалення.

**Вимоги третьої нормальної форми (3НФ):**
1. Таблиця має бути у **другій нормальній формі (2НФ)** (тобто у 1НФ — атомарні значення, відсутність повторюваних груп і наявність первинного ключа — та всі неключові атрибути залежать від усього первинного ключа повністю, а не від його частини).
2. **Відсутність транзитивних залежностей:** кожен неключовий атрибут має залежати безпосередньо від первинного ключа, а не від іншого неключового атрибута (інакше такі залежності виносять в окрему таблицю).

### 4. Які типи обмежень цілісності існують у реляційних базах даних та для чого вони використовуються?
Обмеження цілісності гарантують коректність, узгодженість і достовірність даних безпосередньо на рівні СУБД:
* **`PRIMARY KEY` (первинний ключ):** унікально ідентифікує кожен рядок таблиці та забороняє `NULL`.
* **`FOREIGN KEY` (зовнішній ключ):** забезпечує посилальну цілісність — значення має існувати у пов'язаній таблиці (або бути `NULL`, якщо дозволено), а також задає поведінку при видаленні/оновленні (`RESTRICT`, `CASCADE`, `SET NULL`).
* **`UNIQUE`:** забороняє дублікати значень у стовпці або групі стовпців (наприклад, номер телефону, VIN-код, артикул).
* **`NOT NULL`:** не дозволяє залишати поле порожнім (`NULL`).
* **`CHECK`:** перевіряє виконання довільної логічної умови при вставці чи оновленні рядка (наприклад, `unit_price >= 0` або коректний статус замовлення).

### 5. Чим відрізняється первинний ключ від зовнішнього ключа? Наведіть приклади їх використання.
* **Первинний ключ (`PRIMARY KEY`)** унікально визначає запис у *своїй* таблиці та не може бути `NULL`.
* **Зовнішній ключ (`FOREIGN KEY`)** у поточній таблиці посилається на первинний (або унікальний) ключ *іншої* (або тієї ж) таблиці, задаючи зв'язок між записами.

**Приклади:**
* У таблиці `clients` первинним ключем є `client_id`. У таблиці `vehicles` стовпець `client_id` є зовнішнім ключем до `clients(client_id)` — завдяки цьому кожен автомобіль прив'язаний до конкретного клієнта.
* У таблиці `work_orders` первинний ключ — `order_id`, а `vehicle_id` та `mechanic_id` — зовнішні ключі до `vehicles` і `mechanics`.

### 6. Які типи зв'язків можуть існувати між таблицями в реляційній базі даних? Як вони реалізуються?
* **Один до одного (`1:1`):** одному запису в таблиці А відповідає не більше одного запису в таблиці Б. Реалізується зовнішнім ключем, на який накладено обмеження `UNIQUE` (або спільним первинним/зовнішнім ключем).
* **Один до багатьох (`1:N`):** одному запису в батьківській таблиці може відповідати багато записів у дочірній. Реалізується через `FOREIGN KEY` у дочірній таблиці (наприклад, один клієнт `clients` → багато автомобілів `vehicles`; один замовлення-наряд `work_orders` → багато записів у `order_services`).
* **Багато до багатьох (`M:N`):** записи однієї таблиці можуть пов'язуватися з кількома записами іншої і навпаки. Реалізується через **проміжну таблицю зв'язку** (junction/associative table), яка містить зовнішні ключі на обидві таблиці (наприклад, `order_parts` між `work_orders` і `parts` та `order_services` між `work_orders` і `services`).

### 7. Що таке збережена процедура і які переваги вона надає порівняно зі звичайними SQL-запитами?
**Збережена процедура** — це іменований блок коду (наприклад, на `PL/pgSQL`), збережений безпосередньо в базі даних, який може приймати параметри, містити умови, цикли, транзакційну логіку та викликатися командою `CALL`.

**Переваги перед звичайними SQL-запитами:**
* **Інкапсуляція бізнес-логіки в БД:** складні операції (наприклад, списання запчастини зі складу, додавання позиції до замовлення і перерахунок суми) виконуються узгоджено в одному місці.
* **Менше мережевого трафіку та «кругообігів» запитів:** замість кількох окремих запитів з клієнта/сервера виконується один виклик процедури.
* **Повторне використання та безпека:** одна й та сама процедура може викликатися з різних застосунків, а доступ можна надати саме до процедури, не відкриваючи прямого редагування базових таблиць.

### 8. Для чого використовуються тригери в базах даних? Наведіть приклади практичного застосування.
**Тригер** — це спеціальна процедура/функція, яка автоматично запускається СУБД у відповідь на подію (`INSERT`, `UPDATE`, `DELETE`) вказаної таблиці — *до* (`BEFORE`) або *після* (`AFTER`) цієї події.

**Приклади практичного застосування:**
* **Автоматичний перерахунок підсумків:** після додавання, зміни чи видалення послуг або запчастин у замовленні-наряді автоматично оновлюється `total_amount` у `work_orders`.
* **Валідація та контроль бізнес-правил:** перед додаванням запчастини в замовлення перевіряється, чи достатньо її на складі (`stock_quantity >= quantity`).
* **Аудит і логування змін:** запис історії операцій `INSERT` / `UPDATE` / `DELETE` у журнал (`data_operation_logs`) разом зі старими та новими даними і часом зміни.

### 9. Яка різниця між операторами JOIN у SQL? Коли використовується кожен з них?
* **`INNER JOIN` (або просто `JOIN`):** повертає лише ті рядки, для яких знайдено відповідність в обох таблицях за умовою з'єднання. Використовується, коли потрібні тільки пов'язані дані (наприклад, замовлення-наряди з уже відомими клієнтом, авто та механіком).
* **`LEFT JOIN` (`LEFT OUTER JOIN`):** повертає **усі** рядки з лівої таблиці та відповідні рядки з правої; якщо відповідності немає, поля правої таблиці заповнюються `NULL`. Використовується, коли важливо не загубити записи з головної таблиці (наприклад, вивести всіх механіків і їхню виручку, навіть якщо в когось поки 0 замовлень).
* **`RIGHT JOIN` (`RIGHT OUTER JOIN`):** дзеркальний до `LEFT JOIN` — повертає всі рядки з правої таблиці та збіги з лівої (на практиці частіше переписують через `LEFT JOIN`, помінявши таблиці місцями).
* **`FULL JOIN` (`FULL OUTER JOIN`):** повертає всі рядки з обох таблиць, підставляючи `NULL` там, де пари немає. Використовується для звірки двох наборів даних або пошуку непарних записів з обох боків.
* **`CROSS JOIN`:** формує декартовий добуток рядків двох таблиць (кожен рядок першої з кожним рядком другої). Використовується рідко — наприклад, для генерації комбінацій або матриць.

### 10. Що таке представлення (VIEW) і в яких ситуаціях доцільно його використовувати?
**Представлення (`VIEW`)** — це збережений у базі даних іменований SQL-запит, який поводиться як віртуальна таблиця: при зверненні до нього (`SELECT * FROM view_name`) СУБД виконує лежачий в основі запит.

**Коли доцільно використовувати:**
* **Спрощення складних запитів:** щоб не повторювати багатотабличні `JOIN` та агрегації в коді застосунку або звітах (наприклад, `v_open_work_orders`).
* **Безпека та обмеження доступу:** можна надати користувачу права лише на `VIEW`, приховавши чутливі колонки або інші таблиці.
* **Стабільний інтерфейс для застосунку/звітів:** якщо структура базових таблиць змінюється, представлення може зберегти зручний формат вихідних полів для клієнтів.

### 11. Як забезпечується захист від SQL-ін'єкцій при розробці застосунків, що працюють з базами даних?
Основні засоби захисту:
* **Параметризовані запити (prepared statements / bind parameters):** дані користувача передаються окремо від SQL-коду (наприклад, через `%s` у `psycopg2`), а не склеюються рядками (`f"SELECT ... WHERE id = {user_input}"`), завдяки чому ввід сприймається лише як значення, а не як SQL-команда.
* **Використання ORM або надійних query builder-ів** із коректною параметризацією.
* **Валідація та типізація вхідних даних** на клієнті й сервері (перевірка чисел, форматів, дозволених значень).
* **Принцип найменших прав (least privilege):** обліковий запис застосунку в БД повинен мати лише необхідні права, без зайвих адміністративних привілеїв.

### 12. Які переваги та недоліки має використання ORM порівняно з прямим написанням SQL-запитів?
**Переваги ORM (Object-Relational Mapping):**
* Швидша розробка типового CRUD та робота з об'єктами мови програмування (Python, C# тощо).
* Зручні міграції схеми та менше шаблонного коду для простих запитів.
* Часткова незалежність від діалекту конкретної СУБД.

**Недоліки ORM:**
* Складніше контролювати та оптимізувати складні аналітичні запити, віконні функції, специфічні можливості СУБД чи плани виконання.
* Ризик неефективних запитів (наприклад, проблема `N+1` або зайві колонки), якщо не стежити за згенерованим SQL.
* Додатковий шар абстракції, який ускладнює налагодження при складних помилках.

### 13. Яким чином індекси покращують продуктивність бази даних? Чи завжди варто створювати індекси?
**Індекси** (найчастіше B-дерева у PostgreSQL) — це додаткові структури даних, які зберігають відсортовані значення індексованих стовпців і вказівники на відповідні рядки таблиці. Вони дозволяють СУБД швидко знаходити потрібні записи без повного послідовного сканування всієї таблиці (`Seq Scan`), прискорюючи `SELECT`, `WHERE`, `JOIN`, `ORDER BY` та перевірку унікальності.

**Чи завжди варто створювати індекси? Ні.**
* Кожен індекс займає місце на диску та сповільнює операції запису (`INSERT`, `UPDATE`, `DELETE`), оскільки при зміні даних індекс також потрібно оновлювати.
* У дуже малих таблицях повне сканування часто буває швидшим за звернення до індексу.
* Зайві або невикористовувані індекси лише створюють накладні витрати.

### 14. Що таке транзакція в контексті баз даних і які властивості ACID вона має забезпечувати?
**Транзакція** — це логічна одиниця роботи з базою даних, яка об'єднує одну або кілька операцій так, щоб вони виконувалися як єдине ціле: або всі успішно фіксуються (`COMMIT`), або жодна їхня зміна не застосовується (`ROLLBACK`).

**Властивості ACID:**
* **Atomicity (Атомарність):** «все або нічого» — якщо хоча б одна дія в транзакції завершується помилкою, усі попередні зміни в межах транзакції відкочуються.
* **Consistency (Узгодженість):** транзакція переводить базу з одного коректного стану в інший, зберігаючи всі обмеження цілісності та правила.
* **Isolation (Ізольованість):** паралельні транзакції не повинні заважати одна одній і бачити проміжні неузгоджені зміни.
* **Durability (Довговічність / Надійність):** після успішного `COMMIT` результати транзакції зберігаються і не втрачаються навіть у разі збою живлення чи перезапуску СУБД.

### 15. Які кроки необхідно виконати для оптимізації продуктивності SQL-запитів?
1. **Виміряти й проаналізувати план виконання:** використати `EXPLAIN` або `EXPLAIN ANALYZE`, щоб знайти вузькі місця (дорогі послідовні сканування, важкі сортування чи з'єднання).
2. **Створити або уточнити індекси:** додати індекси для полів фільтрації (`WHERE`), з'єднань (`JOIN`) і сортування (`ORDER BY`), прибрати зайві.
3. **Оптимізувати сам запит:** вибирати лише потрібні стовпці замість `SELECT *`, уникати зайвих підзапитів або фільтрації функціями над індексованим стовпцем, коректно будувати `JOIN` і пагінацію (`LIMIT`).
4. **Оновити статистику та структуру:** виконувати `ANALYZE` / `VACUUM` у PostgreSQL, переглянути схему чи денормалізацію/агрегацію, якщо це виправдано навантаженням.

### 16. Які переваги надає використання Docker для розгортання бази даних у проєкті?
* **Відтворюваність середовища:** однакова версія СУБД і конфігурація запускаються однаково на будь-якому комп'ютері чи сервері без ручного встановлення та конфліктів пакетів.
* **Ізоляція:** база даних працює в окремому контейнері й не засмічує основну операційну систему.
* **Швидкий старт і керування життєвим циклом:** за допомогою `docker-compose.yml` базу можна підняти, зупинити, перезапустити або перестворити однією командою.
* **Зручність роботи з томами та портами:** легко прокинути порт (наприклад, `5433:5432`) і зберігати дані у volume або робити дампи через `docker exec`.

### 17. Як налаштувати підключення до PostgreSQL, що працює в Docker контейнері?
1. **Запустити контейнер із прокинутим портом і заданими обліковими даними** (через `docker run` або `docker-compose.yml`), наприклад, прокинувши порт хоста `5433` на порт контейнера `5432`, вказавши `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` та за потреби змонтувавши volume для збереження даних.
2. **Переконатися, що контейнер запущений і готовий приймати з'єднання** (наприклад, через `docker ps` або `pg_isready`).
3. **У клієнті чи застосунку (наприклад, Python + `psycopg2`) вказати параметри підключення:**
   * `host`: `localhost` або `127.0.0.1` (якщо підключення з хост-машини; якщо з іншого контейнера в тій самій Docker-мережі — ім'я сервісу/контейнера та внутрішній порт `5432`);
   * `port`: прокинутий порт хоста (наприклад, `5433`);
   * `dbname`, `user`, `password`: значення, задані під час створення контейнера.
4. **Винести параметри підключення у змінні середовища або конфігурацію** та перевірити з'єднання тестовим запитом.