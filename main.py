from contextlib import asynccontextmanager
import json
import random
from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from ai_predictor import predictor
from database import get_connection, rows_to_dicts
from seed import seed_database


@asynccontextmanager
async def lifespan(_app: FastAPI):
    seed_database(force_reset=False)
    yield


app = FastAPI(title="MessGap by DOOMS API", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------- Pydantic Schemas ----------


class PlaceOrderRequest(BaseModel):
    campus_id: str = "campus-1"
    pool_id: Optional[str] = None
    meal_id: str
    pickup_slot: str = "7:00–7:30 PM"
    pickup_point: str = "Hostel Gate A – MessGap Desk"
    quantity: int = Field(default=1, ge=1, le=5)
    payment_method: str = "UPI (Swiggy Pay)"
    student_name: str = "Aarav Sharma"
    student_roll: str = "22CS104"


class SimulatePoolRequest(BaseModel):
    count: int = Field(default=3, ge=1, le=20)


class CreateMealRequest(BaseModel):
    restaurant_id: str = "rest-1"
    name: str
    description: str = "Fresh campus batch meal prepared to order."
    category: str = "Rice Bowls"
    is_veg: bool = True
    base_price: int = Field(ge=40, le=300)
    platform_fee: int = 4
    prep_cost: int = Field(default=52, ge=20, le=250)
    packaging_cost: int = 6
    swiggy_batch_fee: int = 8
    target_batch_size: int = Field(default=20, ge=5, le=100)
    min_confirm_threshold: int = Field(default=10, ge=3, le=50)
    max_capacity: int = Field(default=45, ge=10, le=200)
    tag: str = "New Batch Meal"


class UpdateMealRequest(BaseModel):
    base_price: Optional[int] = Field(default=None, ge=40, le=300)
    max_capacity: Optional[int] = Field(default=None, ge=5, le=200)
    available_today: Optional[bool] = None


class BatchActionRequest(BaseModel):
    action: str  # accept | reject | mark_preparing | mark_ready


class VerifyPickupRequest(BaseModel):
    code: str  # Accepts Order ID (MG-XXXX), 4-digit OTP, or full QR payload


# ---------- Helpers ----------


def enrich_pools(conn, campus_id: Optional[str] = None) -> List[Dict[str, Any]]:
    query = """
        SELECT
            p.*,
            r.name AS restaurant_name,
            r.rating AS restaurant_rating,
            r.distance_km AS restaurant_distance_km,
            r.prep_time_mins AS restaurant_prep_mins,
            m.name AS meal_name,
            m.description AS meal_description,
            m.category AS meal_category,
            m.is_veg AS is_veg,
            m.base_price AS base_price,
            m.platform_fee AS platform_fee,
            m.gst AS gst,
            m.final_price AS final_price,
            m.regular_price AS regular_price,
            m.prep_cost AS prep_cost,
            m.packaging_cost AS packaging_cost,
            m.swiggy_batch_fee AS swiggy_batch_fee,
            m.max_capacity AS max_capacity,
            m.available_today AS available_today,
            m.is_best_value AS is_best_value,
            m.accent_color AS accent_color,
            m.tag AS meal_tag,
            COALESCE(
                (SELECT SUM(o.quantity) FROM orders o
                 WHERE o.pool_id = p.id AND o.status != 'CANCELLED_REFUNDED'),
                0
            ) AS real_orders_qty
        FROM pools p
        JOIN restaurants r ON p.restaurant_id = r.id
        JOIN meals m ON p.meal_id = m.id
    """
    params: List[Any] = []
    if campus_id:
        query += " WHERE p.campus_id = ?"
        params.append(campus_id)
    query += " ORDER BY p.pickup_slot ASC, real_orders_qty + p.simulated_peer_orders DESC"

    rows = rows_to_dicts(conn.execute(query, params).fetchall())
    for row in rows:
        current_orders = int(row["simulated_peer_orders"]) + int(row["real_orders_qty"])
        target = int(row["target_orders"])
        min_thresh = int(row["min_threshold"])
        row["current_orders"] = current_orders
        row["progress_pct"] = min(100, int(round((current_orders / max(1, target)) * 100)))
        row["min_met"] = current_orders >= min_thresh
        row["remaining_to_target"] = max(0, target - current_orders)
        row["savings_per_meal"] = max(0, int(row["regular_price"]) - int(row["final_price"]))
        row["confirmation_rule"] = (
            f"Auto-confirms at {target} orders or at {row['cutoff_label']} if ≥{min_thresh} orders; "
            "100% instant refund if below threshold or rejected."
        )
    return rows


def compute_meal_unit_economics(meal: Dict[str, Any], batch_qty: int = 25) -> Dict[str, Any]:
    final_price = int(meal["final_price"])
    prep_cost = int(meal["prep_cost"])
    packaging_cost = int(meal["packaging_cost"])
    swiggy_fee = int(meal["swiggy_batch_fee"])
    net_profit_per_meal = final_price - prep_cost - packaging_cost - swiggy_fee
    margin_pct = round((net_profit_per_meal / max(1, final_price)) * 100, 1)

    # Compare with standard single-delivery Swiggy order economics
    regular_price = int(meal["regular_price"])
    single_prep = int(round(prep_cost * 1.18))
    single_pack = packaging_cost * 2
    single_commission_and_delivery = int(round(regular_price * 0.31))
    single_profit = regular_price - single_prep - single_pack - single_commission_and_delivery
    single_margin_pct = round((single_profit / max(1, regular_price)) * 100, 1)

    return {
        "meal_id": meal["id"],
        "meal_name": meal["name"],
        "pooled_student_price": final_price,
        "pooled_prep_cost": prep_cost,
        "pooled_packaging_cost": packaging_cost,
        "swiggy_batch_fee": swiggy_fee,
        "net_profit_per_meal": net_profit_per_meal,
        "pooled_margin_pct": margin_pct,
        "batch_profit_at_qty": net_profit_per_meal * max(1, batch_qty),
        "single_order_price": regular_price,
        "single_order_profit": single_profit,
        "single_margin_pct": single_margin_pct,
        "single_batch_equivalent_profit": single_profit * max(1, batch_qty),
        "profit_lift_pct": round(
            ((net_profit_per_meal - single_profit) / max(1, single_profit)) * 100, 1
        ),
    }


def enrich_orders(conn, campus_id: Optional[str] = None) -> List[Dict[str, Any]]:
    query = """
        SELECT
            o.*,
            m.name AS meal_name,
            m.is_veg AS is_veg,
            m.base_price AS base_price,
            m.platform_fee AS platform_fee,
            m.regular_price AS regular_price,
            r.name AS restaurant_name,
            r.distance_km AS restaurant_distance_km,
            p.status AS pool_status,
            p.target_orders AS pool_target_orders,
            p.simulated_peer_orders AS pool_simulated_peer_orders,
            p.cutoff_label AS cutoff_label
        FROM orders o
        JOIN meals m ON o.meal_id = m.id
        JOIN restaurants r ON o.restaurant_id = r.id
        JOIN pools p ON o.pool_id = p.id
    """
    params: List[Any] = []
    if campus_id:
        query += " WHERE o.campus_id = ?"
        params.append(campus_id)
    query += " ORDER BY o.created_at DESC"
    orders = rows_to_dicts(conn.execute(query, params).fetchall())
    for order in orders:
        real_qty = conn.execute(
            "SELECT COALESCE(SUM(quantity), 0) FROM orders WHERE pool_id = ? AND status != 'CANCELLED_REFUNDED'",
            (order["pool_id"],),
        ).fetchone()[0]
        order["pool_current_orders"] = int(order["pool_simulated_peer_orders"]) + int(real_qty)
    return orders


# ---------- API Endpoints ----------


@app.get("/api/health")
def health() -> Dict[str, str]:
    return {"status": "ok", "service": "MessGap by DOOMS"}


@app.get("/api/bootstrap")
def bootstrap(campus_id: str = "campus-1") -> Dict[str, Any]:
    conn = get_connection()
    campuses = rows_to_dicts(conn.execute("SELECT * FROM campuses").fetchall())
    for c in campuses:
        c["pickup_points"] = json.loads(c["pickup_points_json"])

    active_campus = next((c for c in campuses if c["id"] == campus_id), campuses[0])
    restaurants = rows_to_dicts(conn.execute("SELECT * FROM restaurants").fetchall())
    meals = rows_to_dicts(
        conn.execute(
            """
            SELECT m.*, r.name AS restaurant_name, r.rating AS restaurant_rating,
                   r.distance_km AS restaurant_distance_km, r.badge AS restaurant_badge
            FROM meals m
            JOIN restaurants r ON m.restaurant_id = r.id
            ORDER BY m.is_best_value DESC, m.final_price ASC
            """
        ).fetchall()
    )
    pools = enrich_pools(conn, active_campus["id"])
    orders = enrich_orders(conn, active_campus["id"])
    conn.close()

    return {
        "campuses": campuses,
        "active_campus": active_campus,
        "restaurants": restaurants,
        "meals": meals,
        "pools": pools,
        "orders": orders,
        "demo_notice": "Simulated campus prototype data. Illustrative prices & batches for demonstration.",
    }


@app.get("/api/meals")
def list_meals(
    campus_id: str = "campus-1",
    veg_only: Optional[bool] = None,
    non_veg_only: Optional[bool] = None,
    max_price: Optional[int] = None,
    best_value: Optional[bool] = None,
    available_today: Optional[bool] = None,
    search: Optional[str] = None,
) -> Dict[str, Any]:
    conn = get_connection()
    pools = enrich_pools(conn, campus_id)
    meals = rows_to_dicts(
        conn.execute(
            """
            SELECT m.*, r.name AS restaurant_name, r.rating AS restaurant_rating,
                   r.distance_km AS restaurant_distance_km, r.badge AS restaurant_badge
            FROM meals m
            JOIN restaurants r ON m.restaurant_id = r.id
            """
        ).fetchall()
    )
    conn.close()

    pool_by_meal: Dict[str, List[Dict[str, Any]]] = {}
    for p in pools:
        pool_by_meal.setdefault(p["meal_id"], []).append(p)

    filtered = []
    for m in meals:
        if veg_only and not m["is_veg"]:
            continue
        if non_veg_only and m["is_veg"]:
            continue
        if max_price is not None and m["final_price"] > max_price:
            continue
        if best_value and not m["is_best_value"]:
            continue
        if available_today and not m["available_today"]:
            continue
        if search:
            q = search.strip().lower()
            if q and q not in m["name"].lower() and q not in m["restaurant_name"].lower() and q not in m["category"].lower():
                continue
        m["pools"] = pool_by_meal.get(m["id"], [])
        m["savings"] = max(0, int(m["regular_price"]) - int(m["final_price"]))
        filtered.append(m)

    return {"meals": filtered, "count": len(filtered)}


@app.get("/api/pools")
def get_pools(campus_id: str = "campus-1") -> Dict[str, Any]:
    conn = get_connection()
    pools = enrich_pools(conn, campus_id)
    conn.close()
    return {"pools": pools}


@app.post("/api/orders")
def place_order(req: PlaceOrderRequest) -> Dict[str, Any]:
    conn = get_connection()
    cur = conn.cursor()

    meal = cur.execute("SELECT * FROM meals WHERE id = ?", (req.meal_id,)).fetchone()
    if not meal:
        conn.close()
        raise HTTPException(status_code=404, detail="Meal not found")

    pool = None
    if req.pool_id:
        pool = cur.execute("SELECT * FROM pools WHERE id = ?", (req.pool_id,)).fetchone()

    if not pool:
        pool = cur.execute(
            """
            SELECT * FROM pools
            WHERE campus_id = ? AND meal_id = ? AND pickup_slot = ? AND status != 'REJECTED'
            LIMIT 1
            """,
            (req.campus_id, req.meal_id, req.pickup_slot),
        ).fetchone()

    if not pool:
        new_pool_id = f"pool-{random.randint(1000, 9999)}"
        cutoff_map = {
            "7:00–7:30 PM": ("Cutoff 6:25 PM", 24),
            "7:30–8:00 PM": ("Cutoff 6:55 PM", 54),
            "8:00–8:30 PM": ("Cutoff 7:25 PM", 84),
        }
        c_label, c_mins = cutoff_map.get(req.pickup_slot, ("Cutoff 6:45 PM", 35))
        cur.execute(
            """
            INSERT INTO pools (
                id, campus_id, restaurant_id, meal_id, pickup_slot, cutoff_label,
                cutoff_minutes_left, target_orders, min_threshold, simulated_peer_orders, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                new_pool_id,
                req.campus_id,
                meal["restaurant_id"],
                meal["id"],
                req.pickup_slot,
                c_label,
                c_mins,
                meal["target_batch_size"],
                meal["min_confirm_threshold"],
                0,
                "BUILDING",
            ),
        )
        pool = cur.execute("SELECT * FROM pools WHERE id = ?", (new_pool_id,)).fetchone()

    if pool["status"] in ("REJECTED", "EXPIRED_REFUNDED"):
        conn.close()
        raise HTTPException(status_code=400, detail="This batch pool is closed")

    order_id = f"MG-{random.randint(5000, 9999)}"
    otp = f"{random.randint(1000, 9999)}"
    qr_payload = f"MESSGAP|{order_id}|OTP:{otp}|CAMPUS:{req.campus_id}"
    unit_price = int(meal["final_price"])
    total_paid = unit_price * req.quantity

    order_status = "CONFIRMED"
    if pool["status"] == "PREPARING":
        order_status = "PREPARING"
    elif pool["status"] == "READY_FOR_PICKUP":
        order_status = "READY_FOR_PICKUP"

    cur.execute(
        """
        INSERT INTO orders (
            id, pool_id, campus_id, restaurant_id, meal_id, student_name, student_roll,
            is_demo_user, quantity, unit_final_price, total_paid, pickup_point,
            pickup_slot, payment_method, status, pickup_otp, qr_payload, refund_note, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            order_id,
            pool["id"],
            req.campus_id,
            meal["restaurant_id"],
            meal["id"],
            req.student_name,
            req.student_roll,
            1,
            req.quantity,
            unit_price,
            total_paid,
            req.pickup_point,
            pool["pickup_slot"],
            req.payment_method,
            order_status,
            otp,
            qr_payload,
            None,
            datetime.now().strftime("%Y-%m-%d %H:%M"),
        ),
    )

    # Recalculate pool progress & auto-confirm if target met
    real_qty = cur.execute(
        "SELECT COALESCE(SUM(quantity), 0) FROM orders WHERE pool_id = ? AND status != 'CANCELLED_REFUNDED'",
        (pool["id"],),
    ).fetchone()[0]
    total_qty = int(pool["simulated_peer_orders"]) + int(real_qty)

    if total_qty >= int(pool["target_orders"]) and pool["status"] == "BUILDING":
        cur.execute("UPDATE pools SET status = 'BATCH_CONFIRMED' WHERE id = ?", (pool["id"],))

    conn.commit()
    orders = enrich_orders(conn, req.campus_id)
    created_order = next((o for o in orders if o["id"] == order_id), None)
    pools = enrich_pools(conn, req.campus_id)
    updated_pool = next((p for p in pools if p["id"] == pool["id"]), None)
    conn.close()

    return {
        "order": created_order,
        "pool": updated_pool,
        "message": "Preorder confirmed! Pickup QR & OTP generated.",
    }


@app.post("/api/pools/{pool_id}/simulate")
def simulate_pool_demand(pool_id: str, req: SimulatePoolRequest) -> Dict[str, Any]:
    conn = get_connection()
    cur = conn.cursor()
    pool = cur.execute("SELECT * FROM pools WHERE id = ?", (pool_id,)).fetchone()
    if not pool:
        conn.close()
        raise HTTPException(status_code=404, detail="Pool not found")

    new_sim = int(pool["simulated_peer_orders"]) + req.count
    cur.execute("UPDATE pools SET simulated_peer_orders = ? WHERE id = ?", (new_sim, pool_id))

    real_qty = cur.execute(
        "SELECT COALESCE(SUM(quantity), 0) FROM orders WHERE pool_id = ? AND status != 'CANCELLED_REFUNDED'",
        (pool_id,),
    ).fetchone()[0]
    total_qty = new_sim + int(real_qty)

    if total_qty >= int(pool["target_orders"]) and pool["status"] == "BUILDING":
        cur.execute("UPDATE pools SET status = 'BATCH_CONFIRMED' WHERE id = ?", (pool_id,))

    conn.commit()
    pools = enrich_pools(conn, pool["campus_id"])
    updated_pool = next((p for p in pools if p["id"] == pool_id), None)
    conn.close()
    return {"pool": updated_pool}


@app.post("/api/orders/{order_id}/cancel")
def cancel_order(order_id: str) -> Dict[str, Any]:
    conn = get_connection()
    cur = conn.cursor()
    order = cur.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    if not order:
        conn.close()
        raise HTTPException(status_code=404, detail="Order not found")

    if order["status"] in ("COLLECTED", "CANCELLED_REFUNDED"):
        conn.close()
        raise HTTPException(status_code=400, detail="Order cannot be cancelled in its current state")

    refund_note = f"100% instant refund of ₹{order['total_paid']} initiated to {order['payment_method']}."
    cur.execute(
        "UPDATE orders SET status = 'CANCELLED_REFUNDED', refund_note = ? WHERE id = ?",
        (refund_note, order_id),
    )
    conn.commit()
    orders = enrich_orders(conn, order["campus_id"])
    updated = next((o for o in orders if o["id"] == order_id), None)
    conn.close()
    return {"order": updated, "message": refund_note}


# ---------- Restaurant Partner Endpoints ----------


@app.get("/api/restaurant/{restaurant_id}/dashboard")
def restaurant_dashboard(
    restaurant_id: str,
    day_of_week: str = "Friday",
    campus_event: str = "Normal Week",
) -> Dict[str, Any]:
    conn = get_connection()
    restaurant = conn.execute("SELECT * FROM restaurants WHERE id = ?", (restaurant_id,)).fetchone()
    if not restaurant:
        conn.close()
        raise HTTPException(status_code=404, detail="Restaurant not found")

    rest_dict = dict(restaurant)
    meals = rows_to_dicts(
        conn.execute("SELECT * FROM meals WHERE restaurant_id = ? ORDER BY final_price ASC", (restaurant_id,)).fetchall()
    )

    all_pools = enrich_pools(conn)
    rest_pools = [p for p in all_pools if p["restaurant_id"] == restaurant_id]

    orders = enrich_orders(conn)
    rest_orders = [o for o in orders if o["restaurant_id"] == restaurant_id]

    campus = conn.execute("SELECT * FROM campuses WHERE id = 'campus-1'").fetchone()
    mess_skip = int(campus["mess_skip_rate"]) if campus else 68
    conn.close()

    total_preorders = sum(p["current_orders"] for p in rest_pools if p["status"] not in ("REJECTED", "EXPIRED_REFUNDED"))
    active_meal_types = len({p["meal_id"] for p in rest_pools if p["current_orders"] > 0})
    primary_slot = rest_pools[0]["pickup_slot"] if rest_pools else "7:00–7:30 PM"

    unit_economics = []
    for m in meals:
        pool_qty = sum(p["current_orders"] for p in rest_pools if p["meal_id"] == m["id"])
        unit_economics.append(compute_meal_unit_economics(m, max(15, pool_qty)))

    # AI Demand Prediction for this restaurant's meals
    forecast_inputs = []
    for m in meals:
        confirmed_qty = sum(p["current_orders"] for p in rest_pools if p["meal_id"] == m["id"])
        forecast_inputs.append(
            {
                "meal_id": m["id"],
                "name": m["name"],
                "restaurant_name": rest_dict["name"],
                "is_veg": m["is_veg"],
                "final_price": m["final_price"],
                "rating": rest_dict["rating"],
                "confirmed_orders": confirmed_qty,
            }
        )
    ai_forecast = predictor.predict_for_meals(
        forecast_inputs,
        day_of_week=day_of_week,
        mess_skip_rate=mess_skip,
        campus_event=campus_event,
    )

    # Slot-wise analytics for Recharts
    slot_summary: Dict[str, Dict[str, Any]] = {}
    for p in rest_pools:
        slot = p["pickup_slot"]
        entry = slot_summary.setdefault(slot, {"slot": slot, "orders": 0, "revenue": 0, "profit": 0})
        qty = p["current_orders"]
        profit_per = int(p["final_price"]) - int(p["prep_cost"]) - int(p["packaging_cost"]) - int(p["swiggy_batch_fee"])
        entry["orders"] += qty
        entry["revenue"] += qty * int(p["final_price"])
        entry["profit"] += qty * profit_per

    return {
        "restaurant": rest_dict,
        "kpis": {
            "total_preorders": total_preorders,
            "meal_types": active_meal_types,
            "primary_pickup_slot": primary_slot,
            "estimated_batch_revenue": sum(s["revenue"] for s in slot_summary.values()),
            "estimated_batch_profit": sum(s["profit"] for s in slot_summary.values()),
        },
        "batches": rest_pools,
        "meals": meals,
        "orders": rest_orders,
        "unit_economics": unit_economics,
        "ai_forecast": ai_forecast,
        "slot_analytics": list(slot_summary.values()),
    }


@app.post("/api/restaurant/meals")
def create_meal(req: CreateMealRequest) -> Dict[str, Any]:
    conn = get_connection()
    cur = conn.cursor()
    meal_id = f"meal-{random.randint(100, 999)}"
    final_price = req.base_price + req.platform_fee
    regular_price = int(round(final_price * 1.45))

    cur.execute(
        """
        INSERT INTO meals (
            id, restaurant_id, name, description, category, is_veg,
            base_price, platform_fee, gst, final_price, regular_price,
            prep_cost, packaging_cost, swiggy_batch_fee, target_batch_size,
            min_confirm_threshold, max_capacity, available_today, is_best_value,
            accent_color, tag
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            meal_id,
            req.restaurant_id,
            req.name,
            req.description,
            req.category,
            1 if req.is_veg else 0,
            req.base_price,
            req.platform_fee,
            0,
            final_price,
            regular_price,
            req.prep_cost,
            req.packaging_cost,
            req.swiggy_batch_fee,
            req.target_batch_size,
            req.min_confirm_threshold,
            req.max_capacity,
            1,
            1 if final_price <= 100 else 0,
            "#1BA672" if req.is_veg else "#FC8019",
            req.tag,
        ),
    )

    # Also open an active 7:00-7:30 PM pool on campus-1 so students immediately discover it!
    pool_id = f"pool-{random.randint(100, 999)}"
    cur.execute(
        """
        INSERT INTO pools (
            id, campus_id, restaurant_id, meal_id, pickup_slot, cutoff_label,
            cutoff_minutes_left, target_orders, min_threshold, simulated_peer_orders, status
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            pool_id,
            "campus-1",
            req.restaurant_id,
            meal_id,
            "7:00–7:30 PM",
            "Cutoff 6:25 PM",
            24,
            req.target_batch_size,
            req.min_confirm_threshold,
            0,
            "BUILDING",
        ),
    )

    conn.commit()
    created = dict(cur.execute("SELECT * FROM meals WHERE id = ?", (meal_id,)).fetchone())
    conn.close()
    return {"meal": created, "pool_id": pool_id}


@app.patch("/api/restaurant/meals/{meal_id}")
def update_meal(meal_id: str, req: UpdateMealRequest) -> Dict[str, Any]:
    conn = get_connection()
    cur = conn.cursor()
    meal = cur.execute("SELECT * FROM meals WHERE id = ?", (meal_id,)).fetchone()
    if not meal:
        conn.close()
        raise HTTPException(status_code=404, detail="Meal not found")

    base_price = req.base_price if req.base_price is not None else int(meal["base_price"])
    final_price = base_price + int(meal["platform_fee"]) + int(meal["gst"])
    max_capacity = req.max_capacity if req.max_capacity is not None else int(meal["max_capacity"])
    available_today = (
        (1 if req.available_today else 0)
        if req.available_today is not None
        else int(meal["available_today"])
    )

    cur.execute(
        """
        UPDATE meals
        SET base_price = ?, final_price = ?, max_capacity = ?, available_today = ?,
            is_best_value = ?
        WHERE id = ?
        """,
        (base_price, final_price, max_capacity, available_today, 1 if final_price <= 100 else 0, meal_id),
    )
    conn.commit()
    updated = dict(cur.execute("SELECT * FROM meals WHERE id = ?", (meal_id,)).fetchone())
    conn.close()
    return {"meal": updated}


@app.delete("/api/restaurant/meals/{meal_id}")
def delete_meal(meal_id: str) -> Dict[str, str]:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM meals WHERE id = ?", (meal_id,))
    conn.commit()
    conn.close()
    return {"deleted": meal_id}


@app.post("/api/restaurant/batches/{pool_id}/action")
def batch_action(pool_id: str, req: BatchActionRequest) -> Dict[str, Any]:
    conn = get_connection()
    cur = conn.cursor()
    pool = cur.execute("SELECT * FROM pools WHERE id = ?", (pool_id,)).fetchone()
    if not pool:
        conn.close()
        raise HTTPException(status_code=404, detail="Batch pool not found")

    action = req.action
    if action == "accept":
        cur.execute("UPDATE pools SET status = 'BATCH_CONFIRMED' WHERE id = ?", (pool_id,))
        cur.execute(
            "UPDATE orders SET status = 'CONFIRMED' WHERE pool_id = ? AND status NOT IN ('COLLECTED', 'CANCELLED_REFUNDED')",
            (pool_id,),
        )
    elif action == "mark_preparing":
        cur.execute("UPDATE pools SET status = 'PREPARING' WHERE id = ?", (pool_id,))
        cur.execute(
            "UPDATE orders SET status = 'PREPARING' WHERE pool_id = ? AND status NOT IN ('COLLECTED', 'CANCELLED_REFUNDED')",
            (pool_id,),
        )
    elif action == "mark_ready":
        cur.execute("UPDATE pools SET status = 'READY_FOR_PICKUP' WHERE id = ?", (pool_id,))
        cur.execute(
            "UPDATE orders SET status = 'READY_FOR_PICKUP' WHERE pool_id = ? AND status NOT IN ('COLLECTED', 'CANCELLED_REFUNDED')",
            (pool_id,),
        )
    elif action == "reject":
        cur.execute("UPDATE pools SET status = 'REJECTED' WHERE id = ?", (pool_id,))
        cur.execute(
            """
            UPDATE orders
            SET status = 'CANCELLED_REFUNDED',
                refund_note = 'Batch declined by restaurant partner. 100% instant refund processed.'
            WHERE pool_id = ? AND status NOT IN ('COLLECTED', 'CANCELLED_REFUNDED')
            """,
            (pool_id,),
        )
    else:
        conn.close()
        raise HTTPException(status_code=400, detail="Unsupported action")

    conn.commit()
    pools = enrich_pools(conn)
    updated_pool = next((p for p in pools if p["id"] == pool_id), None)
    conn.close()
    return {"pool": updated_pool}


@app.post("/api/restaurant/verify-pickup")
def verify_pickup(req: VerifyPickupRequest) -> Dict[str, Any]:
    raw = req.code.strip()
    if not raw:
        raise HTTPException(status_code=400, detail="Enter Order ID, 4-digit OTP, or scan QR payload")

    conn = get_connection()
    cur = conn.cursor()

    order_id_candidate = raw
    otp_candidate = raw
    if raw.startswith("MESSGAP|"):
        parts = raw.split("|")
        if len(parts) >= 2:
            order_id_candidate = parts[1]
        for part in parts:
            if part.startswith("OTP:"):
                otp_candidate = part.replace("OTP:", "")

    order = cur.execute(
        """
        SELECT * FROM orders
        WHERE UPPER(id) = UPPER(?) OR pickup_otp = ? OR qr_payload = ?
        ORDER BY created_at DESC LIMIT 1
        """,
        (order_id_candidate, otp_candidate, raw),
    ).fetchone()

    if not order:
        conn.close()
        raise HTTPException(status_code=404, detail=f"No matching MessGap order found for '{raw}'")

    if order["status"] == "CANCELLED_REFUNDED":
        conn.close()
        raise HTTPException(status_code=400, detail=f"Order {order['id']} was cancelled & refunded")

    if order["status"] == "COLLECTED":
        conn.close()
        return {"order": dict(order), "already_collected": True, "message": f"Order {order['id']} was already collected."}

    cur.execute("UPDATE orders SET status = 'COLLECTED' WHERE id = ?", (order["id"],))
    conn.commit()

    orders = enrich_orders(conn)
    verified = next((o for o in orders if o["id"] == order["id"]), None)
    conn.close()
    return {
        "order": verified,
        "already_collected": False,
        "message": f"Verified! Order {order['id']} marked as COLLECTED.",
    }


# ---------- AI & Swiggy Admin Endpoints ----------


@app.get("/api/ai/forecast")
def get_ai_forecast(
    campus_id: str = "campus-1",
    day_of_week: str = "Friday",
    mess_skip_rate: Optional[int] = None,
    campus_event: str = "Normal Week",
) -> Dict[str, Any]:
    conn = get_connection()
    campus = conn.execute("SELECT * FROM campuses WHERE id = ?", (campus_id,)).fetchone()
    skip_rate = mess_skip_rate if mess_skip_rate is not None else (int(campus["mess_skip_rate"]) if campus else 68)
    pools = enrich_pools(conn, campus_id)
    meals = rows_to_dicts(
        conn.execute(
            """
            SELECT m.*, r.name AS restaurant_name, r.rating AS restaurant_rating
            FROM meals m JOIN restaurants r ON m.restaurant_id = r.id
            """
        ).fetchall()
    )
    conn.close()

    inputs = []
    for m in meals:
        confirmed_qty = sum(
            p["current_orders"]
            for p in pools
            if p["meal_id"] == m["id"] and p["status"] not in ("REJECTED", "EXPIRED_REFUNDED")
        )
        inputs.append(
            {
                "meal_id": m["id"],
                "name": m["name"],
                "restaurant_name": m["restaurant_name"],
                "is_veg": m["is_veg"],
                "final_price": m["final_price"],
                "rating": m["restaurant_rating"],
                "confirmed_orders": confirmed_qty,
            }
        )

    return predictor.predict_for_meals(
        inputs,
        day_of_week=day_of_week,
        mess_skip_rate=skip_rate,
        campus_event=campus_event,
    )


@app.get("/api/admin/overview")
def admin_overview() -> Dict[str, Any]:
    conn = get_connection()
    campuses = rows_to_dicts(conn.execute("SELECT * FROM campuses").fetchall())
    for c in campuses:
        c["pickup_points"] = json.loads(c["pickup_points_json"])
    restaurants = rows_to_dicts(conn.execute("SELECT * FROM restaurants").fetchall())
    pools = enrich_pools(conn)
    orders = enrich_orders(conn)
    meals = rows_to_dicts(conn.execute("SELECT * FROM meals").fetchall())
    conn.close()

    active_pools = [p for p in pools if p["status"] not in ("REJECTED", "EXPIRED_REFUNDED")]
    total_pooled_orders = sum(p["current_orders"] for p in active_pools)
    total_gmv = sum(p["current_orders"] * int(p["final_price"]) for p in active_pools)
    total_student_savings = sum(p["current_orders"] * int(p["savings_per_meal"]) for p in active_pools)
    swiggy_platform_rev = sum(
        p["current_orders"] * (int(p["platform_fee"]) + int(p["swiggy_batch_fee"]))
        for p in active_pools
    )

    partner_summary = []
    for r in restaurants:
        r_pools = [p for p in active_pools if p["restaurant_id"] == r["id"]]
        r_orders = sum(p["current_orders"] for p in r_pools)
        r_gmv = sum(p["current_orders"] * int(p["final_price"]) for p in r_pools)
        r_profit = sum(
            p["current_orders"] * (int(p["final_price"]) - int(p["prep_cost"]) - int(p["packaging_cost"]) - int(p["swiggy_batch_fee"]))
            for p in r_pools
        )
        partner_summary.append(
            {
                **r,
                "active_pools": len(r_pools),
                "total_orders": r_orders,
                "gmv": r_gmv,
                "net_partner_profit": r_profit,
            }
        )

    pilot_trend = [
        {"day": "Mon", "pooledOrders": 88, "singleOrders": 24, "fulfillmentCostPerOrder": 11},
        {"day": "Tue", "pooledOrders": 102, "singleOrders": 29, "fulfillmentCostPerOrder": 10},
        {"day": "Wed", "pooledOrders": 118, "singleOrders": 27, "fulfillmentCostPerOrder": 9},
        {"day": "Thu", "pooledOrders": 135, "singleOrders": 31, "fulfillmentCostPerOrder": 8},
        {"day": "Fri", "pooledOrders": max(145, total_pooled_orders), "singleOrders": 36, "fulfillmentCostPerOrder": 7},
    ]

    swiggy_mcp_capabilities = [
        {
            "capability": "Restaurant Discovery & Ratings",
            "source": "Swiggy Partner Catalog / MCP (Simulated in prototype)",
            "status": "Integrated (Simulated)",
            "notes": "Uses Swiggy restaurant metadata, ratings & hygiene scores without building a separate fleet.",
        },
        {
            "capability": "Pooled Demand Aggregation Engine",
            "source": "MessGap Core Service",
            "status": "Live in Prototype",
            "notes": "Groups student orders by campus + restaurant + meal + pickup window with cutoff & refund rules.",
        },
        {
            "capability": "Batch Order Creation via MCP",
            "source": "Swiggy Order MCP (Subject to tool availability)",
            "status": "Proposed Integration Boundary",
            "notes": "Requires verified Swiggy MCP batch-order & consolidated-delivery endpoints before claiming live execution.",
        },
        {
            "capability": "Campus Pickup Fulfillment MVP",
            "source": "Approved Campus Collection Points + QR/OTP",
            "status": "Live in Prototype",
            "notes": "Eliminates individual last-mile rider cost by consolidating pickup at hostel desks.",
        },
    ]

    return {
        "kpis": {
            "active_campuses": len(campuses),
            "partner_restaurants": len(restaurants),
            "total_pooled_orders": total_pooled_orders,
            "total_gmv": total_gmv,
            "total_student_savings": total_student_savings,
            "swiggy_net_revenue": swiggy_platform_rev,
            "avg_batch_size": round(total_pooled_orders / max(1, len(active_pools)), 1),
            "delivery_cost_reduction_pct": 74,
        },
        "campuses": campuses,
        "partners": partner_summary,
        "pools": pools,
        "recent_orders": orders[:20],
        "meals_count": len(meals),
        "pilot_trend": pilot_trend,
        "swiggy_mcp_capabilities": swiggy_mcp_capabilities,
    }


@app.post("/api/demo/reset")
def reset_demo() -> Dict[str, str]:
    seed_database(force_reset=True)
    return {"status": "reset", "message": "Demo database restored to initial clean state."}
