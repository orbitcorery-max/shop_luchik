"""Заполняет products.stock случайными числами 0..500."""
import asyncio
import random
import asyncpg

DB_URL = "postgresql://glekov:StrongPass123!@localhost:5433/sql_shop"


async def main():
    conn = await asyncpg.connect(DB_URL)
    try:
        rows = await conn.fetch("SELECT id FROM products")
        print(f"Товаров: {len(rows)}")

        updates = [(random.randint(0, 500), r["id"]) for r in rows]
        await conn.executemany("UPDATE products SET stock = $1 WHERE id = $2", updates)
        print(f"Обновлено: {len(updates)}")

        summary = await conn.fetchrow(
            "SELECT COUNT(*) AS total, "
            "SUM(CASE WHEN stock = 0 THEN 1 ELSE 0 END) AS out_of_stock, "
            "ROUND(AVG(stock), 1) AS avg_stock, "
            "MAX(stock) AS max_stock "
            "FROM products"
        )
        print(f"\nИтого товаров: {summary['total']}")
        print(f"Нет в наличии (stock=0): {summary['out_of_stock']}")
        print(f"Средний остаток: {summary['avg_stock']}")
        print(f"Максимальный остаток: {summary['max_stock']}")
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(main())
