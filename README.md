<img width="1126" height="703" alt="Screenshot 2026-12-01 215946" src="https://github.com/user-attachments/assets/542d514e-25db-4cb2-bb06-477d3b0f9ddd" />
<img width="1198" height="718" alt="Screenshot 2026-12-01 215931" src="https://github.com/user-attachments/assets/6df86b95-cfd4-4832-8ffd-f4482826902d" />
<img width="1004" height="523" alt="Screenshot 2026-12-01 215918" src="https://github.com/user-attachments/assets/14e7532c-79a8-432f-87de-7f2d67b6dd6b" />
<img width="1134" height="709" alt="Screenshot 2026-12-01 215910" src="https://github.com/user-attachments/assets/8ddeccf7-5294-4d4c-906a-10d75265ae94" />
<img width="1183" height="705" alt="Screenshot 2026-12-01 215855" src="https://github.com/user-attachments/assets/835e6520-a139-4e60-98d7-701f9dde2886" />
<img width="1511" height="848" alt="Screenshot 2026-12-01 215406" src="https://github.com/user-attachments/assets/6d589fcc-7c43-415b-b2d3-22d05b1ffc06" />
<img width="1315" height="594" alt="Screenshot 2026-12-01 212653" src="https://github.com/user-attachments/assets/f8b6aa3d-e02d-4f4e-a3c0-1ca5cad5a29f" />
<img width="1543" height="825" alt="Screenshot 2026-12-01 210534" src="https://github.com/user-attachments/assets/a2936fda-36af-4022-8147-37052e37d252" />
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
