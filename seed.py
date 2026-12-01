import json
from datetime import datetime, timedelta
from database import get_connection, init_db


def seed_database(force_reset: bool = False) -> None:
    init_db()
    conn = get_connection()
    cur = conn.cursor()

    existing = cur.execute("SELECT COUNT(*) FROM campuses").fetchone()[0]
    if existing > 0 and not force_reset:
        conn.close()
        return

    if force_reset:
        cur.executescript(
            """
            DELETE FROM orders;
            DELETE FROM pools;
            DELETE FROM meals;
            DELETE FROM restaurants;
            DELETE FROM campuses;
            """
        )

    campuses = [
        (
            "campus-1",
            "NIT Trichy · Amber & Opal Hostels (Demo)",
            "Amber Hostel Campus",
            "Amber, Opal & Zircon Blocks",
            "Tiruchirappalli",
            3400,
            "Idli + Vada + Sambar",
            "Dal Tadka + Plain Rice + Cabbage Poriyal",
            "Vegetable rice + Sambar + Curd",
            68,
            json.dumps(
                [
                    "Hostel Gate A – MessGap Desk",
                    "Central Quadrangle Kiosk",
                    "Library North Bay",
                ]
            ),
        ),
        (
            "campus-2",
            "IIT Madras · Cauvery & Godavari Zone (Demo)",
            "Cauvery Hostel Zone",
            "Cauvery, Krishna & Tapti Hostels",
            "Chennai",
            4200,
            "Pongal + Medu Vada",
            "Rajma Chawal + Jeera Aloo",
            "Lauki Sabzi + Roti + Plain Khichdi",
            72,
            json.dumps(
                [
                    "Cauvery Main Porch Desk",
                    "SAC Courtyard Pickup Hub",
                ]
            ),
        ),
    ]

    cur.executemany(
        """
        INSERT INTO campuses (
            id, name, short_name, hostel_cluster, city, active_students,
            mess_breakfast, mess_lunch, mess_dinner, mess_skip_rate, pickup_points_json
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        campuses,
    )

    restaurants = [
        (
            "rest-1",
            "Campus Kitchen",
            "North & South Indian Meals, Rice Bowls",
            4.5,
            1280,
            0.8,
            18,
            75,
            1,
            "Top Campus Partner",
        ),
        (
            "rest-2",
            "Nizam Biryani House",
            "Hyderabadi Biryani & Kebabs",
            4.6,
            2140,
            1.2,
            22,
            60,
            1,
            "Student Favorite",
        ),
        (
            "rest-3",
            "Bowl & Spice Co.",
            "Healthy Bowls, Curries & Combos",
            4.4,
            890,
            0.9,
            16,
            55,
            1,
            "High Margin Batch",
        ),
        (
            "rest-4",
            "Tandoor Express",
            "Thalis, Parathas & North Indian",
            4.3,
            760,
            1.5,
            20,
            50,
            1,
            "Value Combos",
        ),
    ]

    cur.executemany(
        """
        INSERT INTO restaurants (
            id, name, cuisine, rating, rating_count, distance_km,
            prep_time_mins, max_slot_capacity, is_partner_active, badge
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        restaurants,
    )

    # Note: final_price = base_price + platform_fee + gst (all-inclusive transparent student price!)
    meals = [
        (
            "meal-1",
            "rest-1",
            "Chicken Rice",
            "Aromatic basmati rice tossed with tender spiced chicken, caramelized onions & raita.",
            "Rice Bowls",
            0,
            95,
            4,
            0,
            99,
            149,
            55,
            6,
            8,
            25,
            10,
            50,
            1,
            1,
            "#FC8019",
            "Most Pooled",
        ),
        (
            "meal-2",
            "rest-1",
            "Paneer Meal",
            "Rich paneer butter masala served with jeera rice, 2 soft rotis & mint chutney.",
            "Combos",
            1,
            85,
            4,
            0,
            89,
            135,
            48,
            6,
            8,
            20,
            10,
            45,
            1,
            1,
            "#1BA672",
            "Best Value Veg",
        ),
        (
            "meal-3",
            "rest-1",
            "Veg Biryani",
            "Slow-cooked dum veg biryani with seasonal veggies, whole spices & cooling raita.",
            "Biryani",
            1,
            75,
            4,
            0,
            79,
            125,
            42,
            5,
            7,
            20,
            10,
            45,
            1,
            1,
            "#0F8A65",
            "Under ₹80",
        ),
        (
            "meal-4",
            "rest-2",
            "Chicken Biryani",
            "Classic Hyderabadi dum chicken biryani portioned for dinner with mirchi ka salan.",
            "Biryani",
            0,
            95,
            4,
            0,
            99,
            159,
            57,
            6,
            8,
            25,
            12,
            50,
            1,
            1,
            "#E43B4F",
            "Campus Hit",
        ),
        (
            "meal-5",
            "rest-3",
            "Paneer Tikka Rice Bowl",
            "Charred tandoori paneer cubes over herb-infused rice with makhani drizzle.",
            "Rice Bowls",
            1,
            95,
            4,
            0,
            99,
            149,
            52,
            6,
            8,
            20,
            8,
            40,
            1,
            1,
            "#1BA672",
            "Protein Rich",
        ),
        (
            "meal-6",
            "rest-3",
            "Dal Makhani & Jeera Rice",
            "24-hour simmered black lentils with butter-tossed jeera rice & pickled onions.",
            "Combos",
            1,
            105,
            4,
            0,
            109,
            155,
            56,
            6,
            8,
            18,
            8,
            35,
            1,
            0,
            "#F59E0B",
            "Comfort Bowl",
        ),
        (
            "meal-7",
            "rest-4",
            "Chole Bhature Combo",
            "Amritsari spiced chickpeas with 2 fluffy bhature, lassi shot & green chili.",
            "Combos",
            1,
            91,
            4,
            0,
            95,
            139,
            49,
            6,
            8,
            20,
            8,
            40,
            1,
            1,
            "#FC8019",
            "Under ₹100",
        ),
        (
            "meal-8",
            "rest-4",
            "Butter Chicken Mini Thali",
            "Creamy butter chicken, 2 butter naans, jeera rice & gulab jamun.",
            "Thali",
            0,
            125,
            4,
            0,
            129,
            189,
            72,
            8,
            9,
            18,
            8,
            35,
            1,
            0,
            "#E43B4F",
            "Deluxe Thali",
        ),
    ]

    cur.executemany(
        """
        INSERT INTO meals (
            id, restaurant_id, name, description, category, is_veg,
            base_price, platform_fee, gst, final_price, regular_price,
            prep_cost, packaging_cost, swiggy_batch_fee, target_batch_size,
            min_confirm_threshold, max_capacity, available_today, is_best_value,
            accent_color, tag
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        meals,
    )

    # Pools grouped by campus + restaurant + meal + pickup_slot
    # Note: Campus Kitchen has 18 + 14 + 10 = 42 orders in 7:00-7:30 PM slot!
    pools = [
        (
            "pool-1",
            "campus-1",
            "rest-1",
            "meal-1",
            "7:00–7:30 PM",
            "Cutoff 6:25 PM",
            24,
            25,
            10,
            18,
            "BUILDING",
        ),
        (
            "pool-2",
            "campus-1",
            "rest-1",
            "meal-2",
            "7:00–7:30 PM",
            "Cutoff 6:25 PM",
            24,
            14,
            10,
            13,
            "BATCH_CONFIRMED",
        ),
        (
            "pool-3",
            "campus-1",
            "rest-1",
            "meal-3",
            "7:00–7:30 PM",
            "Cutoff 6:25 PM",
            24,
            20,
            10,
            10,
            "BUILDING",
        ),
        (
            "pool-4",
            "campus-1",
            "rest-2",
            "meal-4",
            "7:30–8:00 PM",
            "Cutoff 6:55 PM",
            54,
            25,
            12,
            22,
            "BUILDING",
        ),
        (
            "pool-5",
            "campus-1",
            "rest-3",
            "meal-5",
            "7:30–8:00 PM",
            "Cutoff 6:55 PM",
            54,
            20,
            8,
            14,
            "BUILDING",
        ),
        (
            "pool-6",
            "campus-1",
            "rest-4",
            "meal-7",
            "8:00–8:30 PM",
            "Cutoff 7:25 PM",
            84,
            20,
            8,
            9,
            "BUILDING",
        ),
        (
            "pool-7",
            "campus-1",
            "rest-4",
            "meal-8",
            "8:00–8:30 PM",
            "Cutoff 7:25 PM",
            84,
            18,
            8,
            11,
            "BUILDING",
        ),
        (
            "pool-8",
            "campus-1",
            "rest-3",
            "meal-6",
            "7:30–8:00 PM",
            "Cutoff 6:55 PM",
            54,
            18,
            8,
            7,
            "BUILDING",
        ),
        # Campus 2 pools so switching campus works smoothly too!
        (
            "pool-9",
            "campus-2",
            "rest-2",
            "meal-4",
            "7:00–7:30 PM",
            "Cutoff 6:25 PM",
            24,
            25,
            12,
            19,
            "BUILDING",
        ),
        (
            "pool-10",
            "campus-2",
            "rest-1",
            "meal-2",
            "7:00–7:30 PM",
            "Cutoff 6:25 PM",
            24,
            20,
            10,
            15,
            "BUILDING",
        ),
    ]

    cur.executemany(
        """
        INSERT INTO pools (
            id, campus_id, restaurant_id, meal_id, pickup_slot, cutoff_label,
            cutoff_minutes_left, target_orders, min_threshold, simulated_peer_orders, status
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        pools,
    )

    now = datetime.now()
    # One pre-existing confirmed/ready order for the demo student so My Orders + Pickup Verify are immediately testable!
    orders = [
        (
            "MG-4082",
            "pool-2",
            "campus-1",
            "rest-1",
            "meal-2",
            "Aarav Sharma",
            "22CS104",
            1,
            1,
            89,
            89,
            "Hostel Gate A – MessGap Desk",
            "7:00–7:30 PM",
            "UPI (Swiggy Pay)",
            "READY_FOR_PICKUP",
            "4821",
            "MESSGAP|MG-4082|OTP:4821|CAMPUS:campus-1",
            None,
            (now - timedelta(minutes=35)).strftime("%Y-%m-%d %H:%M"),
        )
    ]

    cur.executemany(
        """
        INSERT INTO orders (
            id, pool_id, campus_id, restaurant_id, meal_id, student_name,
            student_roll, is_demo_user, quantity, unit_final_price, total_paid,
            pickup_point, pickup_slot, payment_method, status, pickup_otp,
            qr_payload, refund_note, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        orders,
    )

    conn.commit()
    conn.close()
