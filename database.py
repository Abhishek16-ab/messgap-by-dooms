import sqlite3
from pathlib import Path
from typing import Any, Dict, List

DB_PATH = Path(__file__).resolve().parent / "messgap.db"


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db() -> None:
    conn = get_connection()
    cur = conn.cursor()

    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS campuses (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            short_name TEXT NOT NULL,
            hostel_cluster TEXT NOT NULL,
            city TEXT NOT NULL,
            active_students INTEGER NOT NULL,
            mess_breakfast TEXT NOT NULL,
            mess_lunch TEXT NOT NULL,
            mess_dinner TEXT NOT NULL,
            mess_skip_rate INTEGER NOT NULL,
            pickup_points_json TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS restaurants (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            cuisine TEXT NOT NULL,
            rating REAL NOT NULL,
            rating_count INTEGER NOT NULL,
            distance_km REAL NOT NULL,
            prep_time_mins INTEGER NOT NULL,
            max_slot_capacity INTEGER NOT NULL,
            is_partner_active INTEGER NOT NULL DEFAULT 1,
            badge TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS meals (
            id TEXT PRIMARY KEY,
            restaurant_id TEXT NOT NULL,
            name TEXT NOT NULL,
            description TEXT NOT NULL,
            category TEXT NOT NULL,
            is_veg INTEGER NOT NULL,
            base_price INTEGER NOT NULL,
            platform_fee INTEGER NOT NULL,
            gst INTEGER NOT NULL,
            final_price INTEGER NOT NULL,
            regular_price INTEGER NOT NULL,
            prep_cost INTEGER NOT NULL,
            packaging_cost INTEGER NOT NULL,
            swiggy_batch_fee INTEGER NOT NULL,
            target_batch_size INTEGER NOT NULL,
            min_confirm_threshold INTEGER NOT NULL,
            max_capacity INTEGER NOT NULL,
            available_today INTEGER NOT NULL DEFAULT 1,
            is_best_value INTEGER NOT NULL DEFAULT 0,
            accent_color TEXT NOT NULL,
            tag TEXT NOT NULL,
            FOREIGN KEY (restaurant_id) REFERENCES restaurants(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS pools (
            id TEXT PRIMARY KEY,
            campus_id TEXT NOT NULL,
            restaurant_id TEXT NOT NULL,
            meal_id TEXT NOT NULL,
            pickup_slot TEXT NOT NULL,
            cutoff_label TEXT NOT NULL,
            cutoff_minutes_left INTEGER NOT NULL,
            target_orders INTEGER NOT NULL,
            min_threshold INTEGER NOT NULL,
            simulated_peer_orders INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL,
            FOREIGN KEY (campus_id) REFERENCES campuses(id),
            FOREIGN KEY (restaurant_id) REFERENCES restaurants(id) ON DELETE CASCADE,
            FOREIGN KEY (meal_id) REFERENCES meals(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS orders (
            id TEXT PRIMARY KEY,
            pool_id TEXT NOT NULL,
            campus_id TEXT NOT NULL,
            restaurant_id TEXT NOT NULL,
            meal_id TEXT NOT NULL,
            student_name TEXT NOT NULL,
            student_roll TEXT NOT NULL,
            is_demo_user INTEGER NOT NULL DEFAULT 1,
            quantity INTEGER NOT NULL,
            unit_final_price INTEGER NOT NULL,
            total_paid INTEGER NOT NULL,
            pickup_point TEXT NOT NULL,
            pickup_slot TEXT NOT NULL,
            payment_method TEXT NOT NULL,
            status TEXT NOT NULL,
            pickup_otp TEXT NOT NULL,
            qr_payload TEXT NOT NULL,
            refund_note TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY (pool_id) REFERENCES pools(id) ON DELETE CASCADE
        );
        """
    )

    conn.commit()
    conn.close()


def rows_to_dicts(rows: List[sqlite3.Row]) -> List[Dict[str, Any]]:
    return [dict(r) for r in rows]
