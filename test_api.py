import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent))
from main import app
from seed import seed_database


@pytest.fixture(autouse=True)
def reset_db():
    seed_database(force_reset=True)
    yield


client = TestClient(app)


def test_bootstrap_and_initial_seed():
    res = client.get("/api/bootstrap?campus_id=campus-1")
    assert res.status_code == 200
    data = res.json()
    assert data["active_campus"]["mess_dinner"] == "Vegetable rice + Sambar + Curd"
    assert len(data["meals"]) >= 8
    chicken_pool = next(p for p in data["pools"] if p["meal_name"] == "Chicken Rice")
    assert chicken_pool["current_orders"] == 18
    assert chicken_pool["target_orders"] == 25
    assert chicken_pool["status"] == "BUILDING"


def test_meal_filters():
    res = client.get("/api/meals?campus_id=campus-1&veg_only=true&max_price=100")
    assert res.status_code == 200
    meals = res.json()["meals"]
    assert len(meals) >= 3
    assert all(m["is_veg"] == 1 and m["final_price"] <= 100 for m in meals)


def test_end_to_end_order_pooling_and_pickup_verification():
    # 1. Place student preorder into Chicken Rice pool (18 -> 20)
    order_res = client.post(
        "/api/orders",
        json={
            "campus_id": "campus-1",
            "pool_id": "pool-1",
            "meal_id": "meal-1",
            "pickup_slot": "7:00–7:30 PM",
            "pickup_point": "Hostel Gate A – MessGap Desk",
            "quantity": 2,
            "payment_method": "UPI (Swiggy Pay)",
        },
    )
    assert order_res.status_code == 200
    order_data = order_res.json()
    order = order_data["order"]
    assert order["id"].startswith("MG-")
    assert len(order["pickup_otp"]) == 4
    assert order_data["pool"]["current_orders"] == 20

    # 2. Simulate +5 peer orders -> hits 25 target -> auto-confirms batch!
    sim_res = client.post("/api/pools/pool-1/simulate", json={"count": 5})
    assert sim_res.status_code == 200
    assert sim_res.json()["pool"]["current_orders"] == 25
    assert sim_res.json()["pool"]["status"] == "BATCH_CONFIRMED"

    # 3. Restaurant marks preparing & ready
    assert client.post("/api/restaurant/batches/pool-1/action", json={"action": "mark_preparing"}).status_code == 200
    ready_res = client.post("/api/restaurant/batches/pool-1/action", json={"action": "mark_ready"})
    assert ready_res.status_code == 200
    assert ready_res.json()["pool"]["status"] == "READY_FOR_PICKUP"

    # 4. Staff verifies pickup with OTP -> marks COLLECTED
    verify_res = client.post("/api/restaurant/verify-pickup", json={"code": order["pickup_otp"]})
    assert verify_res.status_code == 200
    assert verify_res.json()["order"]["status"] == "COLLECTED"


def test_restaurant_reject_auto_refunds_orders():
    order_res = client.post(
        "/api/orders",
        json={
            "campus_id": "campus-1",
            "pool_id": "pool-3",
            "meal_id": "meal-3",
            "pickup_slot": "7:00–7:30 PM",
            "pickup_point": "Hostel Gate A – MessGap Desk",
            "quantity": 1,
            "payment_method": "Swiggy Money",
        },
    )
    order_id = order_res.json()["order"]["id"]

    rej_res = client.post("/api/restaurant/batches/pool-3/action", json={"action": "reject"})
    assert rej_res.status_code == 200
    assert rej_res.json()["pool"]["status"] == "REJECTED"

    boot = client.get("/api/bootstrap?campus_id=campus-1").json()
    cancelled = next(o for o in boot["orders"] if o["id"] == order_id)
    assert cancelled["status"] == "CANCELLED_REFUNDED"
    assert "refund" in cancelled["refund_note"].lower()


def test_restaurant_dashboard_ai_and_menu_crud():
    dash_res = client.get("/api/restaurant/rest-1/dashboard?day_of_week=Friday")
    assert dash_res.status_code == 200
    dash = dash_res.json()
    assert dash["kpis"]["total_preorders"] == 57
    assert len(dash["ai_forecast"]["forecasts"]) >= 3
    assert len(dash["unit_economics"]) >= 3

    # Add meal
    add_res = client.post(
        "/api/restaurant/meals",
        json={
            "restaurant_id": "rest-1",
            "name": "Rajma Chawal Bowl",
            "description": "Homestyle rajma with basmati rice",
            "category": "Rice Bowls",
            "is_veg": True,
            "base_price": 75,
            "prep_cost": 40,
            "max_capacity": 35,
            "target_batch_size": 20,
        },
    )
    assert add_res.status_code == 200
    meal_id = add_res.json()["meal"]["id"]

    # Update price
    upd_res = client.patch(f"/api/restaurant/meals/{meal_id}", json={"base_price": 80})
    assert upd_res.status_code == 200
    assert upd_res.json()["meal"]["final_price"] == 84

    # Delete meal
    del_res = client.delete(f"/api/restaurant/meals/{meal_id}")
    assert del_res.status_code == 200


def test_admin_overview():
    res = client.get("/api/admin/overview")
    assert res.status_code == 200
    data = res.json()
    assert data["kpis"]["active_campuses"] == 2
    assert data["kpis"]["partner_restaurants"] == 4
    assert len(data["swiggy_mcp_capabilities"]) >= 4
