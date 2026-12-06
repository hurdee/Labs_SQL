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