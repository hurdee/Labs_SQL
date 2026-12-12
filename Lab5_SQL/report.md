### Лабораторна робота 5. Керування БД, оптимізація продуктивності та автоматизація

## Загальна інформація

Здобувач освіти: \[Бугайчук Дмитро Петрович\]


Група: \[ІПЗ-32\]


Обраний рівень складності: \[3\]


Середовище виконання: Docker-контейнер `autoservice_db` (PostgreSQL 17, порт `5433`), база даних `autoservice`, клієнт pgAdmin.

## Рівень 1
## 1. Дослідження планів виконання запитів (`EXPLAIN ANALYZE BUFFERS`)

Для аналізу роботи планувальника запитів PostgreSQL 17 над базою даних автосервісу `autoservice` виконано профілювання трьох аналітичних запитів за допомогою `EXPLAIN (ANALYZE, BUFFERS)` до оптимізації та після проведеної оптимізації, щоб зафіксувати зміни у плані, буферах (`shared hit`) і часі виконання.

### 1.1. Високовартісні замовлення-наряди за останні 60 днів (до оптимізації та після оптимізації)

Запит об'єднує таблиці `work_orders`, `vehicles` та `clients`, відбирає замовлення-наряди за останні 60 днів із сумою понад `8000` та сортує їх за спаданням `total_amount`. Перший скріншот фіксує початковий прогін (`00:00:00.043`), а наступний — повторний/післяоптимізаційний замір цього ж запиту (`00:00:00.044`, `Buffers: shared hit=3`, `rows=5`).

**SQL-запит:**

```
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    w.order_id,
    w.opened_at,
    w.total_amount,
    v.license_plate,
    c.full_name
FROM work_orders w
JOIN vehicles v ON w.vehicle_id = v.vehicle_id
JOIN clients c ON v.client_id = c.client_id
WHERE w.opened_at >= NOW() - INTERVAL '60 days'
  AND w.total_amount > 8000
ORDER BY w.total_amount DESC;

```

Результат виконання та аналіз:
На обох прогонах план запиту використовує послідовне сканування `work_orders` (`Seq Scan` із відфільтруванням 45 рядків), два `Hash Join` (`vehicles` і `clients`) та швидке сортування `Sort` (`quicksort`, `Memory: 25kB`, `rows=5`). Усі сторінки читаються з буферного кешу (`Buffers: shared hit=3`), а час виконання залишається в межах ~`0.043–0.044` с.

Скріншот:
![](screenshots/image1.png)
![](screenshots/image4.png)

### 1.2. Агрегація виручки та кількості замовлень по активних механіках (до оптимізації та після оптимізації)

Запит виконує `LEFT JOIN` між активними механіками (`m.is_active = TRUE`) та `work_orders`, підраховує кількість замовлень (`COUNT`) і загальну виручку (`COALESCE(SUM(...), 0)`) з групуванням і сортуванням за спаданням виручки. Зафіксовано початковий план (`00:00:00.058`) та контрольний замір після оптимізації (`00:00:00.059`, `Buffers: shared hit=2`).

**SQL-запит:**

```
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    m.mechanic_id,
    m.full_name,
    COUNT(w.order_id) AS orders_count,
    COALESCE(SUM(w.total_amount), 0) AS total_revenue
FROM mechanics m
LEFT JOIN work_orders w ON m.mechanic_id = w.mechanic_id
WHERE m.is_active = TRUE
GROUP BY m.mechanic_id, m.full_name
ORDER BY total_revenue DESC;

```

Результат виконання та аналіз:
Запит стабільно виконується за `0.058–0.059` с через `Hash Right Join`, `HashAggregate` (`Memory: 24kB`) та `Sort` (`quicksort`, `Memory: 25kB`) з відсіканням неактивних механіків і зверненням лише до кешу (`Buffers: shared hit=2`).

Скріншот:
![](screenshots/image2.png)
![](screenshots/image5.png)

### 1.3. Транспортні засоби з великим пробігом та кількістю сервісних візитів (до оптимізації та після оптимізації)

Запит відбирає автомобілі з пробігом понад `250000` км та роком випуску `>= 2015`, підраховує кількість сервісних замовлень (`service_visits`) і сортує за спаданням пробігу. Зафіксовано початковий запуск (`00:00:00.057`) та повторний замір після оптимізації (`00:00:00.071`, `Buffers: shared hit=1`).

**SQL-запит:**

```
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    v.vehicle_id,
    v.make,
    v.model,
    v.mileage_km,
    COUNT(w.order_id) AS service_visits
FROM vehicles v
LEFT JOIN work_orders w ON v.vehicle_id = w.vehicle_id
WHERE v.mileage_km > 250000
  AND v.production_year >= 2015
GROUP BY v.vehicle_id, v.make, v.model, v.mileage_km
ORDER BY v.mileage_km DESC;

```

Результат виконання та аналіз:
Після фільтрації у `vehicles` відсіяно 10 рядків (`rows=0` для заданих умов), а сканування `work_orders` не виконувалося (`never executed`) при зверненні до 1 буфера кешу (`Buffers: shared hit=1`).

Скріншот:
![](screenshots/image3.png)
![](screenshots/image6.png)

## Рівень 2 (Представлення, тригери, правила, аудит, індекси та резервне копіювання)

### 2.1. Створення аналітичних та операційних представлень (`VIEW`)

Створено два представлення: `v_mechanic_workload` для оцінки завантаження механіків і виручки (з виключенням скасованих замовлень `status <> 'cancelled'`) та `v_active_work_orders_detail` для детального перегляду замовлень-нарядів із даними авто, клієнта та механіка.

**SQL-запит (представлення `v_mechanic_workload`):**

```
CREATE OR REPLACE VIEW v_mechanic_workload AS
SELECT
    m.mechanic_id,
    m.full_name,
    m.specialization,
    m.is_active,
    COUNT(w.order_id) AS total_orders,
    COUNT(w.order_id) FILTER (WHERE w.status = 'completed') AS completed_orders,
    COALESCE(SUM(w.total_amount) FILTER (WHERE w.status <> 'cancelled'), 0) AS revenue_amount
FROM mechanics m
LEFT JOIN work_orders w ON m.mechanic_id = w.mechanic_id
GROUP BY m.mechanic_id, m.full_name, m.specialization, m.is_active;

SELECT * FROM v_mechanic_workload ORDER BY revenue_amount DESC;

```

**SQL-запит (представлення `v_active_work_orders_detail`):**

```
CREATE OR REPLACE VIEW v_active_work_orders_detail AS
SELECT
    w.order_id,
    w.status,
    w.opened_at,
    w.closed_at,
    w.total_amount,
    v.license_plate,
    v.make,
    v.model,
    c.full_name AS client_name,
    c.phone AS client_phone,
    m.full_name AS mechanic_name
FROM work_orders w
JOIN vehicles v ON w.vehicle_id = v.vehicle_id
JOIN clients c ON v.client_id = c.client_id
JOIN mechanics m ON w.mechanic_id = m.mechanic_id
WHERE w.status IN ('open', 'in_progress', 'completed');

SELECT * FROM v_active_work_orders_detail ORDER BY opened_at DESC LIMIT 20;

```

Результат виконання та аналіз:
Обидва представлення створено та перевірено без помилок (`00:00:00.249` для `v_mechanic_workload` — 10 механіків; `00:00:00.089` для `v_active_work_orders_detail` — 20 рядків). Агрегатна клаузула `FILTER (WHERE ...)` дозволяє точно розділяти завершені, активні та скасовані замовлення.

Скріншот:
![](screenshots/image7.png)
![](screenshots/image8.png)

### 2.2. Рольовий доступ користувача лише для читання (`autoservice_viewer`)

Створено/оновлено користувача `autoservice_viewer` з можливістю входу (`LOGIN`), надано права `CONNECT` на базу `autoservice`, `USAGE` на схему `public` та `SELECT` лише на визначені таблиці й представлення.

**SQL-запит:**

```
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'autoservice_viewer') THEN
        CREATE ROLE autoservice_viewer WITH LOGIN PASSWORD 'ViewerPass123!';
    ELSE
        ALTER ROLE autoservice_viewer WITH LOGIN PASSWORD 'ViewerPass123!';
    END IF;
END
$$;

GRANT CONNECT ON DATABASE autoservice TO autoservice_viewer;
GRANT USAGE ON SCHEMA public TO autoservice_viewer;

REVOKE ALL PRIVILEGES ON ALL TABLES IN SCHEMA public FROM autoservice_viewer;
GRANT SELECT ON TABLE clients, vehicles, work_orders, v_mechanic_workload, v_active_work_orders_detail TO autoservice_viewer;

SELECT
    grantee,
    table_name,
    privilege_type
FROM information_schema.table_privileges
WHERE grantee = 'autoservice_viewer'
ORDER BY table_name, privilege_type;

```

Результат виконання та аналіз:
Запит виконано за `00:00:00.085`. Вибірка з `information_schema.table_privileges` підтверджує наявність 5 прав `SELECT` (`clients`, `v_active_work_orders_detail`, `v_mechanic_workload`, `vehicles`, `work_orders`) без прав на зміну даних.

Скріншот:
![](screenshots/image11.png)

### 2.3. Правило оновлення через представлення (`CREATE OR REPLACE RULE ... DO INSTEAD`)

Реалізовано правило `rl_update_active_work_orders_detail` (`ON UPDATE TO v_active_work_orders_detail DO INSTEAD`), яке перенаправляє оновлення полів `status` і `total_amount` у базову таблицю `work_orders`.

**SQL-запит:**

```
CREATE OR REPLACE RULE rl_update_active_work_orders_detail AS
ON UPDATE TO v_active_work_orders_detail
DO INSTEAD
UPDATE work_orders
SET
    status = NEW.status,
    total_amount = NEW.total_amount
WHERE order_id = OLD.order_id;

UPDATE v_active_work_orders_detail
SET status = 'in_progress'
WHERE order_id = 53;

SELECT order_id, status, closed_at, total_amount
FROM work_orders
WHERE order_id = 53;

```

Результат виконання та аналіз:
Запит виконано за `00:00:00.077`. Оновлення через представлення `v_active_work_orders_detail` коректно змінило `status` замовлення `order_id = 53` на `'in_progress'`, зберігши `total_amount = 10356.73` у `work_orders`.

Скріншот:
![](screenshots/image12.png)

### 2.4. Тригер автоматичного керування датою закриття замовлення (`closed_at`)

Створено тригерну функцію `trg_work_orders_set_closed_at()` і тригер `trg_work_orders_closed_at` (`BEFORE INSERT OR UPDATE OF status, closed_at ON work_orders`), який автоматично проставляє `CURRENT_TIMESTAMP` при статусі `'completed'` (якщо `closed_at IS NULL`), очищає `closed_at` у `NULL` для `'open'` і `'in_progress'` та контролює узгодженість із `opened_at`.

**SQL-запит (створення функції та тригера):**

```
CREATE OR REPLACE FUNCTION trg_work_orders_set_closed_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF NEW.status = 'completed' AND NEW.closed_at IS NULL THEN
        NEW.closed_at := CURRENT_TIMESTAMP;
    ELSIF NEW.status IN ('open', 'in_progress') THEN
        NEW.closed_at := NULL;
    END IF;

    IF NEW.closed_at IS NOT NULL AND NEW.closed_at < NEW.opened_at THEN
        NEW.closed_at := NEW.opened_at;
    END IF;

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_work_orders_closed_at ON work_orders;

CREATE TRIGGER trg_work_orders_closed_at
BEFORE INSERT OR UPDATE OF status, closed_at ON work_orders
FOR EACH ROW
EXECUTE FUNCTION trg_work_orders_set_closed_at();

```

**SQL-запит (перевірка роботи тригера):**

```
SELECT order_id, status, opened_at, closed_at
FROM work_orders
WHERE status = 'open'
ORDER BY order_id
LIMIT 1;

UPDATE work_orders
SET status = 'completed'
WHERE order_id = (
    SELECT order_id FROM work_orders WHERE status = 'open' ORDER BY order_id LIMIT 1
)
RETURNING order_id, status, opened_at, closed_at;

UPDATE work_orders
SET status = 'open'
WHERE order_id = (
    SELECT order_id FROM work_orders WHERE status = 'completed' AND notes LIKE 'Автогенероване%' ORDER BY order_id DESC LIMIT 1
)
RETURNING order_id, status, opened_at, closed_at;

```

Результат виконання та аналіз:
Тригер створено за `00:00:00.058`, перевірку виконано за `00:00:00.116`. При поверненні замовлення `order_id = 53` у статус `'open'` тригер автоматично встановив `closed_at = [null]`, зберігши `opened_at = 2026-11-15 05:28:40.343027`.

Скріншот:

![](screenshots/image9.png)
![](screenshots/image10.png)

### 2.5. Тригер валідації даних при вставці замовлення-наряду

Створено функцію `trg_validate_work_order_insert()` і тригер `trg_work_orders_validate_insert` (`BEFORE INSERT ON work_orders`), який перевіряє діапазон `total_amount` (`0..1000000`), коректність `status`, дату відкриття `opened_at` та узгодженість `closed_at >= opened_at`.

**SQL-запит:**

```
CREATE OR REPLACE FUNCTION trg_validate_work_order_insert()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF NEW.total_amount IS NULL OR NEW.total_amount < 0 OR NEW.total_amount > 1000000 THEN
        RAISE EXCEPTION 'Некоректна сума замовлення total_amount=% (має бути від 0 до 1000000)', NEW.total_amount;
    END IF;

    IF NEW.status IS NULL OR NEW.status NOT IN ('open', 'in_progress', 'completed', 'cancelled') THEN
        RAISE EXCEPTION 'Некоректний статус замовлення status=%', NEW.status;
    END IF;

    IF NEW.opened_at IS NOT NULL AND NEW.opened_at > CURRENT_TIMESTAMP + INTERVAL '1 day' THEN
        RAISE EXCEPTION 'Дата відкриття opened_at=% не може бути у віддаленому майбутньому', NEW.opened_at;
    END IF;

    IF NEW.closed_at IS NOT NULL AND NEW.opened_at IS NOT NULL AND NEW.closed_at < NEW.opened_at THEN
        RAISE EXCEPTION 'Дата закриття closed_at=% не може бути раніше за opened_at=%', NEW.closed_at, NEW.opened_at;
    END IF;

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_work_orders_validate_insert ON work_orders;

CREATE TRIGGER trg_work_orders_validate_insert
BEFORE INSERT ON work_orders
FOR EACH ROW
EXECUTE FUNCTION trg_validate_work_order_insert();

INSERT INTO work_orders (vehicle_id, mechanic_id, status, total_amount, notes)
VALUES (1, 1, 'open', -500.00, 'Тест валідації некоректної суми');

```

Результат виконання та аналіз:
Спроба вставки запису з від'ємною сумою `-500.00` успішно заблокована (`00:00:00.054`, `ERROR: Некоректна сума замовлення total_amount=-500.00 (має бути від 0 до 1000000)`, `SQL state: P0001`).

Скріншот:
![](screenshots/image13.png)

### 2.6. Система аудиту змін (`audit_log` та `trg_audit_log_changes`)

Створено таблицю журналу змін `audit_log` із полями `JSONB` (`old_data`, `new_data`), фіксацією операції (`INSERT`, `UPDATE`, `DELETE`), часу та користувача, а також тригерну функцію `trg_audit_log_changes()`.

**SQL-запит:**

```
CREATE TABLE IF NOT EXISTS audit_log (
    audit_id SERIAL PRIMARY KEY,
    table_name VARCHAR(100) NOT NULL,
    operation VARCHAR(10) NOT NULL CHECK (operation IN ('INSERT', 'UPDATE', 'DELETE')),
    changed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    changed_by VARCHAR(100) NOT NULL DEFAULT CURRENT_USER,
    old_data JSONB,
    new_data JSONB
);

CREATE OR REPLACE FUNCTION trg_audit_log_changes()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        INSERT INTO audit_log (table_name, operation, changed_at, changed_by, old_data, new_data)
        VALUES (TG_TABLE_NAME, 'INSERT', CURRENT_TIMESTAMP, CURRENT_USER, NULL, to_jsonb(NEW));
        RETURN NEW;
    ELSIF TG_OP = 'UPDATE' THEN
        INSERT INTO audit_log (table_name, operation, changed_at, changed_by, old_data, new_data)
        VALUES (TG_TABLE_NAME, 'UPDATE', CURRENT_TIMESTAMP, CURRENT_USER, to_jsonb(OLD), to_jsonb(NEW));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        INSERT INTO audit_log (table_name, operation, changed_at, changed_by, old_data, new_data)
        VALUES (TG_TABLE_NAME, 'DELETE', CURRENT_TIMESTAMP, CURRENT_USER, to_jsonb(OLD), NULL);
        RETURN OLD;
    END IF;
    RETURN NULL;
END;
$$;

DROP TRIGGER IF EXISTS trg_work_orders_audit ON work_orders;

```

Результат виконання та аналіз:
Запит виконано за `00:00:00.089`. У таблиці `audit_log` зафіксовано запис `audit_id = 1` для `work_orders` з операцією `UPDATE`, користувачем `postgres` і повним знімком попередніх даних у `old_data` (`JSONB`).

Скріншот:
![](screenshots/image14.png)

### 2.7. Часткові індекси та оптимізація вибірки активних замовлень

Створено часткові індекси `idx_work_orders_active_status` та `idx_work_orders_high_value_active`, виконано `ANALYZE work_orders;` і перевірено план вибірки активних замовлень через `EXPLAIN (ANALYZE, BUFFERS)`.

**SQL-запит:**

```
CREATE INDEX IF NOT EXISTS idx_work_orders_active_status
ON work_orders (mechanic_id, opened_at DESC)
WHERE status IN ('open', 'in_progress');

CREATE INDEX IF NOT EXISTS idx_work_orders_high_value_active
ON work_orders (total_amount DESC, opened_at DESC)
WHERE status <> 'cancelled' AND total_amount >= 5000;

ANALYZE work_orders;

EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, mechanic_id, status, opened_at, total_amount
FROM work_orders
WHERE status IN ('open', 'in_progress')
ORDER BY opened_at DESC;

```

Результат виконання та аналіз:
Запит виконано за `00:00:00.062` (`Planning Time: 0.794 ms`, `Execution Time: 0.118 ms`). Для 14 активних рядків із 50 замовлень планувальник обрав `Seq Scan` (`Buffers: shared hit=1`) та `Sort` (`quicksort`, `25kB`), а часткові індекси створено й готові до масштабування даних.

Скріншот:
![](screenshots/image15.png)

### 2.8. Резервне копіювання та відновлення бази даних у Docker

Перевірено цикл відновлення дампу `autoservice_backup.dump` у контейнері `autoservice_db`: копіювання дампу у `/tmp/autoservice_backup.dump`, створення тимчасової бази `autoservice_restore_test`, відновлення через `pg_restore`, перевірка кількості рядків у `work_orders` (`50`) і `audit_log` (`1`) та видалення тестової бази.

**Команди (PowerShell / Docker):**

```
docker exec -i autoservice_db psql -U postgres -c "DROP DATABASE IF EXISTS autoservice_restore_test;"
docker exec -i autoservice_db psql -U postgres -c "CREATE DATABASE autoservice_restore_test;"
docker cp .\backups\autoservice_backup.dump autoservice_db:/tmp/autoservice_backup.dump
docker exec -i autoservice_db pg_restore -U postgres -d autoservice_restore_test --no-owner --no-privileges /tmp/autoservice_backup.dump
docker exec -i autoservice_db psql -U postgres -d autoservice_restore_test -c "SELECT count(*) AS work_orders_cnt FROM work_orders; SELECT count(*) AS audit_cnt FROM audit_log;"
docker exec -i autoservice_db psql -U postgres -c "DROP DATABASE autoservice_restore_test;"

```

Результат виконання та аналіз:
Дамп обсягом `54.6kB` (`56.3kB` transferred) успішно відновлено у тестову базу. Контрольний запит підтвердив наявність 50 записів у `work_orders` та 1 запису в `audit_log`, після чого базу `autoservice_restore_test` видалено.

Скріншот:
![](screenshots/image16.png)

## 3. Виконання завдань: Рівень 3 (Матеріалізовані представлення, каскадні тригери, RBAC, оптимізація та моніторинг)

### 3.1. Матеріалізоване представлення статистики доходів механіків та тригер автооновлення

Створено матеріалізоване представлення `mv_mechanic_revenue_stats` із загальною кількістю замовлень, кількістю завершених замовлень, виручкою (`completed_revenue`) і середнім чеком (`avg_completed_order`), унікальний індекс `ux_mv_mechanic_revenue_stats_id` та тригерну функцію `trg_refresh_mv_mechanic_stats()`.

**SQL-запит:**

```
CREATE MATERIALIZED VIEW IF NOT EXISTS mv_mechanic_revenue_stats AS
SELECT
    m.mechanic_id,
    m.full_name AS mechanic_name,
    COUNT(w.order_id) AS total_orders,
    COUNT(w.order_id) FILTER (WHERE w.status = 'completed') AS completed_orders,
    COALESCE(SUM(w.total_amount) FILTER (WHERE w.status = 'completed'), 0)::NUMERIC(12,2) AS completed_revenue,
    COALESCE(AVG(w.total_amount) FILTER (WHERE w.status = 'completed'), 0)::NUMERIC(12,2) AS avg_completed_order
FROM mechanics m
LEFT JOIN work_orders w ON m.mechanic_id = w.mechanic_id
GROUP BY m.mechanic_id, m.full_name
ORDER BY completed_revenue DESC, m.mechanic_id;

CREATE UNIQUE INDEX IF NOT EXISTS ux_mv_mechanic_revenue_stats_id
ON mv_mechanic_revenue_stats (mechanic_id);

CREATE OR REPLACE FUNCTION trg_refresh_mv_mechanic_stats()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    REFRESH MATERIALIZED VIEW mv_mechanic_revenue_stats;
    RETURN NULL;
END;
$$;

```

Результат виконання та аналіз:
Запит виконано за `00:00:00.075`. Матеріалізоване представлення виводить аналітику по 10 механіках із точністю `NUMERIC(12,2)`, а унікальний індекс по `mechanic_id` забезпечує цілісність і можливість паралельного оновлення.

Скріншот:
![](screenshots/image17.png)

### 3.2. Каскадні тригери перерахунку показників клієнта та присвоєння статусу `[VIP-клієнт]`

Додано до таблиці `clients` поля `total_spent`, `orders_count` і `notes` та реалізовано дворівневу каскадну логіку: тригер 1-го рівня (`trg_cascade_work_order_to_client` на `work_orders`) перераховує показники клієнта через `vehicles`, а тригер 2-го рівня (`trg_clients_vip_cascade` на `clients`) автоматично додає мітку `[VIP-клієнт]` у `notes` при досягненні `total_spent >= 15000`.

**SQL-запит:**

```
ALTER TABLE clients
    ADD COLUMN IF NOT EXISTS total_spent NUMERIC(12,2) NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS orders_count INT NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS notes TEXT;

-- Каскадний тригер 2-го рівня: на оновлення total_spent у clients ставить VIP-мітку
CREATE OR REPLACE FUNCTION trg_cascade_client_vip()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF NEW.total_spent >= 15000 AND COALESCE(NEW.notes, '') NOT LIKE '%[VIP-клієнт]%' THEN
        UPDATE clients
        SET notes = TRIM(BOTH FROM COALESCE(notes || ' ', '') || '[VIP-клієнт]')
        WHERE client_id = NEW.client_id;
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_clients_vip_cascade ON clients;

CREATE TRIGGER trg_clients_vip_cascade
AFTER UPDATE OF total_spent ON clients
FOR EACH ROW
WHEN (NEW.total_spent IS DISTINCT FROM OLD.total_spent)
EXECUTE FUNCTION trg_cascade_client_vip();

-- Каскадний тригер 1-го рівня: зі змін у work_orders перераховує показники клієнта через vehicles
CREATE OR REPLACE FUNCTION trg_cascade_work_order_to_client()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    v_client_id INT;
-- ...

```

Результат виконання та аналіз:
Запит виконано за `00:00:00.074`. На прикладі клієнтки `client_id = 10` (`Оксана Гаврилюк`) зафіксовано перераховані `orders_count = 4`, `total_spent = 28922.97` та автоматичну мітку `[VIP-клієнт]` у `notes`.

Скріншот:
![](screenshots/image18.png)

### 3.3. Ієрархія ролей доступу (`autoservice_user`, `autoservice_moderator`, `autoservice_admin`)

Побудовано ієрархію ролей `autoservice_user` $\rightarrow$ `autoservice_moderator` $\rightarrow$ `autoservice_admin` з успадкуванням прав (`INHERIT`) та розмежуванням привілеїв у схемі `public`.

**SQL-запит:**

```
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'autoservice_user') THEN
        CREATE ROLE autoservice_user NOLOGIN INHERIT;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'autoservice_moderator') THEN
        CREATE ROLE autoservice_moderator NOLOGIN INHERIT;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'autoservice_admin') THEN
        CREATE ROLE autoservice_admin NOLOGIN INHERIT;
    END IF;
END
$$;

GRANT autoservice_user TO autoservice_moderator;
GRANT autoservice_moderator TO autoservice_admin;

GRANT CONNECT ON DATABASE autoservice TO autoservice_user;
GRANT USAGE ON SCHEMA public TO autoservice_user;
GRANT SELECT ON TABLE clients, vehicles, mechanics, work_orders, v_mechanic_workload, v_active_work_orders_detail, mv_mechanic_revenue_stats TO autoservice_user;

GRANT INSERT, UPDATE ON TABLE vehicles, work_orders TO autoservice_moderator;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO autoservice_moderator;

GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO autoservice_admin;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO autoservice_admin;
GRANT ALL PRIVILEGES ON ALL FUNCTIONS IN SCHEMA public TO autoservice_admin;

SELECT
    m.rolname AS role_name,
    r.rolname AS inherits_from
FROM pg_auth_members am
JOIN pg_roles r ON r.oid = am.roleid
JOIN pg_roles m ON m.oid = am.member
WHERE m.rolname IN ('autoservice_user', 'autoservice_moderator', 'autoservice_admin')
ORDER BY m.rolname, r.rolname;

```

Результат виконання та аналіз:
Запит виконано за `00:00:00.063`. Перевірка через `pg_auth_members` підтверджує ланцюжок успадкування: `autoservice_admin` успадковує `autoservice_moderator`, а `autoservice_moderator` успадковує `autoservice_user`.

Скріншот:
![](screenshots/image19.png)

### 3.4. Збережена процедура автоматизованої оптимізації бази даних (`sp_optimize_database`)

Створено процедуру `sp_optimize_database(p_reindex BOOLEAN DEFAULT TRUE)`, яка оновлює статистику таблиць (`ANALYZE`) у схемі `public`, за потреби перебудовує індекси (`REINDEX INDEX`) та оновлює матеріалізоване представлення `mv_mechanic_revenue_stats`.

**SQL-запит:**

```
CREATE OR REPLACE PROCEDURE sp_optimize_database(p_reindex BOOLEAN DEFAULT TRUE)
LANGUAGE plpgsql
AS $$
DECLARE
    r_tbl RECORD;
    r_idx RECORD;
BEGIN
    -- 1. Оновлюємо статистику планувальника для всіх базових таблиць у схемі public
    FOR r_tbl IN
        SELECT tablename
        FROM pg_tables
        WHERE schemaname = 'public'
        ORDER BY tablename
    LOOP
        EXECUTE format('ANALYZE public.%I;', r_tbl.tablename);
    END LOOP;

    -- 2. За потреби перебудовуємо індекси таблиць у схемі public
    IF p_reindex THEN
        FOR r_idx IN
            SELECT indexname
            FROM pg_indexes
            WHERE schemaname = 'public'
              AND indexname NOT LIKE 'ux_mv_%'
            ORDER BY indexname
        LOOP
            EXECUTE format('REINDEX INDEX public.%I;', r_idx.indexname);
        END LOOP;
    END IF;

    -- 3. Оновлюємо матеріалізоване представлення після оптимізації
    REFRESH MATERIALIZED VIEW mv_mechanic_revenue_stats;
END;
$$;

CALL sp_optimize_database(TRUE);

SELECT
    relname AS table_name,
    last_analyze,
    last_autoanalyze
FROM pg_stat_user_tables
WHERE schemaname = 'public'
ORDER BY relname;

```

Результат виконання та аналіз:
Процедура успішно виконана через `CALL sp_optimize_database(TRUE)` за `00:00:00.138`. У `pg_stat_user_tables` зафіксовано актуальні позначки `last_analyze` (`2026-12-12 19:36:12...`) для таблиць схеми `public`.

Скріншот:
![](screenshots/image20.png)

### 3.5. Скрипти моніторингу продуктивності (використання індексів та тривалість запитів)

Реалізовано запити моніторингу продуктивності: виведення статистики використання 31 індексу схеми `public` через `pg_stat_user_indexes` (із розміром та статусом `ACTIVE` / `LOW_USAGE` / `UNUSED`) та перевірку доступності `pg_stat_statements` з аналізом сесій і тривалості запитів через `pg_stat_activity`.

**SQL-запит (моніторинг використання індексів):**

```
SELECT
    s.relname AS table_name,
    s.indexrelname AS index_name,
    s.idx_scan AS index_scans,
    s.idx_tup_read AS tuples_read,
    s.idx_tup_fetch AS tuples_fetched,
    pg_size_pretty(pg_relation_size(s.indexrelid)) AS index_size,
    CASE
        WHEN s.idx_scan = 0 THEN 'UNUSED'
        WHEN s.idx_scan < 5 THEN 'LOW_USAGE'
        ELSE 'ACTIVE'
    END AS usage_status
FROM pg_stat_user_indexes s
WHERE s.schemaname = 'public'
ORDER BY s.idx_scan DESC, pg_relation_size(s.indexrelid) DESC, s.indexrelname;

```

**SQL-запит (моніторинг розширення `pg_stat_statements` та активних запитів):**

```
DO $$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM pg_available_extensions
        WHERE name = 'pg_stat_statements'
    ) AND EXISTS (
        SELECT 1
        FROM pg_extension
        WHERE extname = 'pg_stat_statements'
    ) THEN
        RAISE NOTICE 'pg_stat_statements is enabled';
    ELSE
        RAISE NOTICE 'pg_stat_statements is NOT enabled; using pg_stat_activity and pg_stat_user_tables fallback';
    END IF;
END
$$;

SELECT
    pid,
    usename AS user_name,
    datname AS db_name,
    state,
    wait_event_type,
    wait_event,
    ROUND(EXTRACT(EPOCH FROM (clock_timestamp() - query_start))::NUMERIC, 4) AS query_duration_sec,
    ROUND(EXTRACT(EPOCH FROM (clock_timestamp() - state_change))::NUMERIC, 4) AS state_duration_sec,
    LEFT(REGEXP_REPLACE(query, '\s+', ' ', 'g'), 140) AS query_snippet
FROM pg_stat_activity
WHERE datname = current_database()
  AND pid <> pg_backend_pid()
  AND query NOT ILIKE '%pg_stat_activity%'
ORDER BY query_duration_sec DESC NULLS LAST, pid;

```

Результат виконання та аналіз:
Запит статистики індексів (`00:00:00.086`, 31 індекс) відображає активність сканувань (`index_scans`), прочитані/вибрані кортежі, розмір індексів та їхній статус (`ACTIVE` / `LOW_USAGE`). Другий запит (`00:00:00.135`) безпечно перевіряє `pg_stat_statements` і виводить параметри сесій і тривалості запитів із `pg_stat_activity`.

Скріншот:
![](screenshots/image21.png)
![](screenshots/image22.png)

## 4. Контрольні запитання

### 1. У чому різниця між звичайним представленням (`VIEW`) та матеріалізованим представленням (`MATERIALIZED VIEW`) у PostgreSQL?

Звичайне представлення (`VIEW`) не зберігає власного фізичного набору рядків на диску — при кожному зверненні до нього PostgreSQL виконує підставлений `SELECT`-запит до базових таблиць, тому дані завжди актуальні, але складні агрегації можуть обчислюватися щоразу заново. Матеріалізоване представлення (`MATERIALIZED VIEW`) зберігає результат запиту як окрему фізичну структуру на диску, що забезпечує швидке читання важких аналітичних вибірок, але вимагає явного або тригерного оновлення через `REFRESH MATERIALIZED VIEW` (зокрема з підтримкою `CONCURRENTLY` за наявності унікального індексу).

### 2. Для чого використовують тригери `BEFORE` і `AFTER` та у чому різниця між `FOR EACH ROW` і `FOR EACH STATEMENT`?

Тригери `BEFORE` виконуються до запису або зміни рядка в таблиці й зручні для валідації даних або автоматичного заповнення/коригування полів (`NEW.closed_at`, перевірка сум і дат). Тригери `AFTER` спрацьовують після фіксації зміни рядка/оператора, тому підходять для запису в журнал аудиту (`audit_log`), запуску каскадних перерахунків або оновлення пов'язаних об'єктів. Рівень `FOR EACH ROW` викликає функцію для кожного окремого зміненого рядка (з доступом до `OLD` і `NEW`), тоді як `FOR EACH STATEMENT` викликається один раз на весь SQL-оператор незалежно від кількості зачеплених рядків.

### 3. Як працюють правила (`RULE ... DO INSTEAD`) у PostgreSQL та які є особливості оновлення представлень?

Правило `RULE` переписує дерево запиту ще на етапі аналізу/перезапису запиту до його виконання. Конструкція `DO INSTEAD` замінює вихідну операцію (наприклад, `UPDATE` над представленням) на вказаний SQL-оператор над базовою таблицею. При цьому важливо враховувати порядок виконання правил, можливі побічні ефекти при багаторядкових операціях і те, що `INSTEAD OF`-тригери часто є зручнішою сучасною альтернативою для складних оновлюваних представлень.

### 4. Як організувати рольову модель доступу (`RBAC`) та успадкування прав у PostgreSQL?

Рольова модель у PostgreSQL будується на поєднанні групових ролей (`NOLOGIN`) і користувачів із логіном (`LOGIN`), ієрархії членства через `GRANT <role_a> TO <role_b>` з атрибутом `INHERIT` та точкового надання привілеїв (`CONNECT`, `USAGE`, `SELECT`, `INSERT`, `UPDATE`, `DELETE`, `EXECUTE`) з дотриманням принципу найменших привілеїв. Завдяки успадкуванню вища роль (`autoservice_moderator`, `autoservice_admin`) автоматично отримує права нижчих ролей у ланцюжку без дублювання правил.

### 5. Навіщо потрібні `ANALYZE`, `REINDEX` та моніторинг індексів і запитів для підтримки продуктивності БД?

Команда `ANALYZE` оновлює статистику розподілу даних у системних каталогах, щоб планувальник запитів обирав точні плани та коректні оцінки кількості рядків. `REINDEX` перебудовує індекси, усуваючи роздування (`bloat`) і фрагментацію після активних `INSERT`/`UPDATE`/`DELETE`. Моніторинг через `pg_stat_user_indexes`, `pg_stat_user_tables`, `pg_stat_activity` та `pg_stat_statements` дозволяє вчасно виявляти невикористовувані індекси, надлишкові сканування й повільні запити.

## Висновки

**Самооцінка:** 5/5

**Обґрунтування:** Під час виконання лабораторної роботи №5 на базі даних `autoservice` у PostgreSQL 17 у Docker-контейнері `autoservice_db` я поглибив практичні навички проєктування, автоматизації та адміністрування реляційної бази даних. Навчився читати плани виконання запитів через `EXPLAIN (ANALYZE, BUFFERS)` та фіксувати результати оптимізації, створювати аналітичні та операційні представлення, реалізовувати правила перезапису запитів, валідаційні та аудиторські тригери з `JSONB`, а також матеріалізовані представлення й дворівневі каскадні тригери для автоматичного перерахунку показників і статусу VIP-клієнта. Окремо опрацював ієрархію ролей доступу, процедуру автоматизованої оптимізації `sp_optimize_database`, інструменти моніторингу індексів і запитів, а також повний цикл резервного копіювання та відновлення дампу. Усі завдання рівнів 2–3 виконано, перевірено та задокументовано 22 скріншотами.