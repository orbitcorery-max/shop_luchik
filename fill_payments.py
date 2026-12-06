"""
Заполняет таблицу payments для всех заказов в sql_shop.
Логика: is_paid=True -> success, иначе -> pending/failed.
Запуск: python fill_payments.py
"""

import asyncio
import random
import uuid
from datetime import timedelta

import asyncpg

# ВАЖНО: asyncpg не понимает суффикс "+asyncpg" из SQLAlchemy-стиля,
# поэтому URL пишем в чистом виде.
DB_URL = "postgresql://glekov:StrongPass123!@localhost:5433/sql_shop"

PAYMENT_METHODS = ["card", "cash", "paypal", "bank_transfer", "apple_pay", "google_pay"]


async def main() -> None:
    conn = await asyncpg.connect(DB_URL)
    try:
        orders = await conn.fetch(
            "SELECT id, user_id, total_amount, created_at, status, is_paid FROM orders"
        )
        print(f"Найдено заказов: {len(orders)}")

        existing = await conn.fetchval("SELECT COUNT(*) FROM payments")
        print(f"Уже есть платежей: {existing}")

        if existing > 0:
            paid_ids = {r["order_id"] for r in await conn.fetch("SELECT order_id FROM payments")}
            orders = [o for o in orders if o["id"] not in paid_ids]
            print(f"Заказов без платежа: {len(orders)}")

        rows = []
        for o in orders:
            if o["is_paid"]:
                status = "success"
                # наличные не могут быть "paid online"
                method = random.choice([m for m in PAYMENT_METHODS if m != "cash"])
            else:
                status = random.choices(["pending", "failed"], weights=[0.6, 0.4])[0]
                method = random.choice(PAYMENT_METHODS)

            txn_id = f"TXN-{uuid.uuid4().hex[:16].upper()}"
            created = o["created_at"] + timedelta(minutes=random.randint(1, 60))

            rows.append(
                (
                    o["id"],          # order_id
                    o["user_id"],     # user_id
                    method,           # payment_method
                    o["total_amount"],# amount
                    status,           # status
                    txn_id,           # transaction_id
                    created,          # created_at
                    created,          # updated_at
                )
            )

        if not rows:
            print("Все заказы уже имеют платежи — вставлять нечего.")
            return

        await conn.executemany(
            """
            INSERT INTO payments
                (order_id, user_id, payment_method, amount, status,
                 transaction_id, created_at, updated_at)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
            """,
            rows,
        )
        print(f"Вставлено платежей: {len(rows)}")

        # Итоговая сводка
        summary = await conn.fetch(
            "SELECT status, COUNT(*) AS cnt, SUM(amount) AS total "
            "FROM payments GROUP BY status ORDER BY status"
        )
        print("\nСводка по платежам:")
        for r in summary:
            print(f"  {r['status']:<10} count={r['cnt']:<6} total={r['total']}")

    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(main())