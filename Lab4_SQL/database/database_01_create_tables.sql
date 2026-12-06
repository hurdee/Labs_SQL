-- Таблиця клієнтів автосервісу
CREATE TABLE clients (
    client_id SERIAL PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    phone VARCHAR(25) UNIQUE NOT NULL,
    email VARCHAR(120) UNIQUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Таблиця автомобілів клієнтів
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

-- Таблиця майстрів / механіків
CREATE TABLE mechanics (
    mechanic_id SERIAL PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    specialization VARCHAR(80) NOT NULL,
    hourly_rate NUMERIC(10, 2) NOT NULL CHECK (hourly_rate > 0),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    hired_at DATE NOT NULL DEFAULT CURRENT_DATE
);

-- Таблиця каталогу послуг
CREATE TABLE services (
    service_id SERIAL PRIMARY KEY,
    name VARCHAR(120) UNIQUE NOT NULL,
    category VARCHAR(60) NOT NULL,
    base_price NUMERIC(10, 2) NOT NULL CHECK (base_price >= 0),
    estimated_hours NUMERIC(4, 1) NOT NULL DEFAULT 1.0 CHECK (estimated_hours > 0)
);

-- Таблиця запчастин та витратних матеріалів
CREATE TABLE parts (
    part_id SERIAL PRIMARY KEY,
    sku VARCHAR(40) UNIQUE NOT NULL,
    name VARCHAR(140) NOT NULL,
    stock_quantity INT NOT NULL DEFAULT 0 CHECK (stock_quantity >= 0),
    min_stock_level INT NOT NULL DEFAULT 3 CHECK (min_stock_level >= 0),
    unit_price NUMERIC(10, 2) NOT NULL CHECK (unit_price >= 0)
);

-- Таблиця замовлень-нарядів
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

-- Проміжна таблиця: виконані роботи в замовленні-наряді (M:N)
CREATE TABLE order_services (
    order_id INT NOT NULL,
    service_id INT NOT NULL,
    quantity INT NOT NULL DEFAULT 1 CHECK (quantity > 0),
    unit_price NUMERIC(10, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, service_id),
    FOREIGN KEY (order_id) REFERENCES work_orders(order_id) ON DELETE CASCADE,
    FOREIGN KEY (service_id) REFERENCES services(service_id) ON DELETE RESTRICT
);

-- Проміжна таблиця: списані запчастини в замовленні-наряді (M:N)
CREATE TABLE order_parts (
    order_id INT NOT NULL,
    part_id INT NOT NULL,
    quantity INT NOT NULL DEFAULT 1 CHECK (quantity > 0),
    unit_price NUMERIC(10, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, part_id),
    FOREIGN KEY (order_id) REFERENCES work_orders(order_id) ON DELETE CASCADE,
    FOREIGN KEY (part_id) REFERENCES parts(part_id) ON DELETE RESTRICT
);

-- Індекси для зовнішніх ключів та частих фільтрів/пошуку
CREATE INDEX idx_vehicles_client_id ON vehicles(client_id);
CREATE INDEX idx_vehicles_make_model ON vehicles(make, model);
CREATE INDEX idx_work_orders_vehicle_id ON work_orders(vehicle_id);
CREATE INDEX idx_work_orders_mechanic_id ON work_orders(mechanic_id);
CREATE INDEX idx_work_orders_status ON work_orders(status);
CREATE INDEX idx_parts_name ON parts(name);