# MessGap by DOOMS — Swiggy Campus Preorder Prototype

**Your campus. Your food choices. Your budget.**

MessGap is a Swiggy-native campus food preorder prototype that connects hostel students with nearby restaurant partners via **pooled demand** and **scheduled campus pickup**.

## Project Structure

- `backend/` — Python FastAPI + SQLite + `scikit-learn` Ridge Campus Demand Forecaster
- `frontend/` — React + TypeScript + Tailwind CSS + Recharts + QR Code generator

## Quick Start

### 1. Start the FastAPI Backend (port 8000)
```powershell
cd backend
python -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

### 2. Start the React Frontend (port 5173)
```powershell
cd frontend
npm run dev
```

Open `http://localhost:5173` in your browser.

## What's Implemented (3 Live Portals)

1. **Student App (Swiggy Experience)**
   - **Home**: Campus selector, Today's hostel mess menu (`Vegetable rice + Sambar + Curd`), upcoming pickup windows, affordable meal deals, and student offers.
   - **Meal Discovery**: Search and filter (`Under ₹100`, `Under ₹150`, `Veg`, `Non-Veg`, `Best Value`, `Today's Dinner`) with transparent upfront final prices.
   - **Demand Pooling**: Orders grouped by Campus + Restaurant + Meal + Pickup Window with live progress, cutoff/auto-confirm rules, 100% instant refund policy, and `+3 Peer Orders` simulation.
   - **Checkout & Pickup**: Transparent bill summary, pickup point & slot selection, payment method, Order ID + scannable QR Code + 4-digit Pickup OTP.
   - **My Orders**: Live status tracking (`Confirmed`, `Preparing`, `Ready for pickup`, `Collected`, `Cancelled / Refunded`).
2. **Restaurant Partner Dashboard**
   - Incoming consolidated batches (`Accept`, `Mark Preparing`, `Mark Ready`, `Reject & Refund`).
   - Unit Economics Profit Proof (Pooled Batch vs Single Delivery margin comparison).
   - Pickup Verification via Order ID, 4-digit OTP, or QR payload.
   - AI Campus Demand Prediction (Python `scikit-learn` Ridge model separating confirmed vs advisory predicted demand).
   - Menu Management (add, edit price, toggle availability, delete) & Recharts analytics.
3. **Swiggy Admin Dashboard**
   - Campus management, partner performance, live pool monitoring, Swiggy & MCP capability boundary matrix, and pilot impact charts.
