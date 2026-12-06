from contextlib import contextmanager
import os

import psycopg
from psycopg.rows import dict_row
from fastapi import FastAPI, HTTPException, Security, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import APIKeyHeader
from pydantic import BaseModel

DB_URL = "postgresql://glekov:StrongPass123!@localhost:5433/sql_shop"

# ---------- API key auth ----------
API_KEY = os.getenv("API_KEY", "K7x9mP2qR4sT6vW8yZ1aB3cD5eF7gH9jK2lM4nO6pQ8")
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def verify_api_key(api_key: str = Security(api_key_header)) -> str:
    if not api_key or api_key != API_KEY:
        raise HTTPException(
            status_code=401,
            detail="Invalid or missing API key",
            headers={"WWW-Authenticate": "ApiKey"},
        )
    return api_key


app = FastAPI(
    title="Shop Luchik API",
    description="API поверх базы sql_shop (Docker, PostgreSQL)",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@contextmanager
def db():
    conn = psycopg.connect(DB_URL, row_factory=dict_row)
    try:
        yield conn
    finally:
        conn.close()


# ---------- Модели ----------

class OrderCreate(BaseModel):
    user_id: int
    items: list[dict]


# ---------- Service ----------

@app.get("/health", tags=["service"])
def health():
    with db() as conn, conn.cursor() as cur:
        cur.execute("SELECT 1")
        cur.fetchone()
    return {"status": "ok", "database": "sql_shop"}


# ---------- Users ----------

@app.get("/users/{user_id}", tags=["users"], dependencies=[Depends(verify_api_key)])
def get_user(user_id: int):
    with db() as conn, conn.cursor() as cur:
        cur.execute("SELECT * FROM users WHERE id = %s", (user_id,))
        row = cur.fetchone()
    if row is None:
        raise HTTPException(404, f"User {user_id} not found")
    return row


@app.get("/users/{user_id}/orders", tags=["users"], dependencies=[Depends(verify_api_key)])
def get_user_orders(user_id: int, limit: int = 20, offset: int = 0):
    with db() as conn, conn.cursor() as cur:
        cur.execute("SELECT 1 FROM users WHERE id = %s", (user_id,))
        if cur.fetchone() is None:
            raise HTTPException(404, f"User {user_id} not found")
        cur.execute(
            """
            SELECT id, order_number, status, total_amount, is_paid, created_at
            FROM orders
            WHERE user_id = %s
            ORDER BY created_at DESC
            LIMIT %s OFFSET %s
            """,
            (user_id, limit, offset),
        )
        rows = cur.fetchall()
    return {"user_id": user_id, "count": len(rows), "items": rows}


# ---------- Orders ----------

@app.get("/orders/{order_id}", tags=["orders"], dependencies=[Depends(verify_api_key)])
def get_order(order_id: int):
    with db() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, user_id, order_number, status, total_amount, is_paid,
                   created_at, updated_at, shipping_address_id
            FROM orders WHERE id = %s
            """,
            (order_id,),
        )
        order = cur.fetchone()
        if order is None:
            raise HTTPException(404, f"Order {order_id} not found")

        cur.execute("SELECT * FROM order_items WHERE order_id = %s", (order_id,))
        order["items"] = cur.fetchall()

        cur.execute("SELECT * FROM payments WHERE order_id = %s", (order_id,))
        order["payments"] = cur.fetchall()
    return order


# ---------- Payments ----------

@app.get("/payments/{order_id}", tags=["payments"], dependencies=[Depends(verify_api_key)])
def get_payments_by_order(order_id: int):
    with db() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT * FROM payments WHERE order_id = %s ORDER BY created_at DESC",
            (order_id,),
        )
        rows = cur.fetchall()
    return {"order_id": order_id, "count": len(rows), "items": rows}


# ---------- Analytics ----------

@app.get("/analytics/summary", tags=["analytics"], dependencies=[Depends(verify_api_key)])
def analytics_summary():
    with db() as conn, conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) AS total FROM users")
        users = cur.fetchone()["total"]

        cur.execute(
            "SELECT COUNT(*) AS total, COALESCE(SUM(total_amount),0) AS revenue FROM orders"
        )
        o = cur.fetchone()

        cur.execute(
            """
            SELECT status, COUNT(*) AS cnt, COALESCE(SUM(amount),0) AS total
            FROM payments GROUP BY status ORDER BY status
            """
        )
        payments = cur.fetchall()

        cur.execute(
            """
            SELECT DATE_TRUNC('month', created_at) AS month,
                   COUNT(*) AS orders,
                   COALESCE(SUM(total_amount),0) AS revenue
            FROM orders
            GROUP BY month ORDER BY month DESC LIMIT 12
            """
        )
        monthly = cur.fetchall()

    return {
        "users": users,
        "orders": o["total"],
        "orders_revenue": float(o["revenue"]),
        "payments_by_status": payments,
        "monthly_orders": monthly,
    }